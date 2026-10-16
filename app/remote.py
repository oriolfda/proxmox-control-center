import shlex
import subprocess
import os
import tempfile
from contextlib import contextmanager

from app.credential_store import load_credential_secret
from app.site_config import SITE_CONFIG

SSH_KEY=SITE_CONFIG.provider_config("docker").get(
    "ssh_key_path",
    "/root/.ssh/controlcenter_ed25519",
)


@contextmanager
def _ssh_command(host, command):
    credential_ref=(host.get("credential_refs") or {}).get("ssh")
    private_key=None
    if credential_ref:
        private_key=load_credential_secret(credential_ref).get("private_key")

    temporary=None
    known_hosts_file=None
    key_path=SSH_KEY
    try:
        if private_key:
            temporary=tempfile.NamedTemporaryFile(
                prefix="pcc-ssh-",
                delete=False,
                mode="w",
                encoding="utf-8",
            )
            os.fchmod(temporary.fileno(),0o600)
            temporary.write(str(private_key).rstrip()+"\n")
            temporary.close()
            key_path=temporary.name

        endpoint=(host.get("endpoints") or {}).get("ssh") or {}
        user=str(endpoint.get("user") or "controlcenter")
        port=int(endpoint.get("port") or 22)
        host_key_records=str(endpoint.get("host_key_records") or "").strip()
        known_hosts_args=[]
        if host_key_records:
            known_hosts_file=tempfile.NamedTemporaryFile(
                prefix="pcc-known-hosts-",
                delete=False,
                mode="w",
                encoding="utf-8",
            )
            os.fchmod(known_hosts_file.fileno(),0o600)
            known_hosts_file.write(host_key_records+"\n")
            known_hosts_file.close()
            known_hosts_args=[
                "-o",f"UserKnownHostsFile={known_hosts_file.name}",
                "-o","GlobalKnownHostsFile=/dev/null",
            ]
        yield [
            "ssh",
            "-i",key_path,
            "-p",str(port),
            "-o","BatchMode=yes",
            "-o","ConnectTimeout=3",
            "-o","StrictHostKeyChecking=yes",
            "-o","UpdateHostKeys=no",
            *known_hosts_args,
            f"{user}@{host.get('ip')}",
            command,
        ]
    finally:
        if temporary:
            try:
                os.unlink(temporary.name)
            except FileNotFoundError:
                pass
        if known_hosts_file:
            try:
                os.unlink(known_hosts_file.name)
            except FileNotFoundError:
                pass


def run(host,command,timeout=15,input_text=None):
    if not host:
        raise RuntimeError("Host metadata is unavailable.")

    if host.get("local"):
        cmd=["sh","-lc",command]
    else:
        ip=host.get("ip")
        if not ip:
            raise RuntimeError("Host IP is unavailable.")

        with _ssh_command(host,command) as cmd:
            result=subprocess.run(
                cmd,
                input=input_text,
                capture_output=True,
                text=True,
                timeout=timeout,
            )

    if host.get("local"):
        result=subprocess.run(
            cmd,
            input=input_text,
            capture_output=True,
            text=True,
            timeout=timeout,
        )

    if result.returncode!=0:
        raise RuntimeError(
            result.stderr.strip()
            or result.stdout.strip()
            or "Remote command failed."
        )

    return result.stdout.strip()


def stream(
    host,
    command,
    timeout=900,
    input_text=None,
    on_output=None,
    cancel_check=None,
):
    import queue
    import threading
    import time

    if not host:
        raise RuntimeError("Host metadata is unavailable.")

    if host.get("local"):
        cmd=["sh","-lc",command]
    else:
        ip=host.get("ip")
        if not ip:
            raise RuntimeError("Host IP is unavailable.")

        ssh_context=_ssh_command(host,command)
        cmd=ssh_context.__enter__()

    try:
        process=subprocess.Popen(
            cmd,
            stdin=(
                subprocess.PIPE
                if input_text is not None
                else subprocess.DEVNULL
            ),
            stdout=subprocess.PIPE,
            stderr=subprocess.STDOUT,
            text=True,
            bufsize=1,
        )
    except Exception:
        if not host.get("local"):
            ssh_context.__exit__(*__import__("sys").exc_info())
        raise

    if input_text is not None:
        try:
            process.stdin.write(input_text)
            process.stdin.close()
        except BrokenPipeError:
            pass

    output_queue=queue.Queue()
    reader_finished=threading.Event()

    def read_output():
        try:
            for line in process.stdout:
                output_queue.put(line.rstrip("\n"))
        finally:
            reader_finished.set()

    reader=threading.Thread(
        target=read_output,
        name="controlcenter-remote-stream",
        daemon=True,
    )
    reader.start()

    started=time.monotonic()
    output=[]

    def stop_process():
        if process.poll() is not None:
            return

        process.terminate()

        try:
            process.wait(timeout=5)
        except subprocess.TimeoutExpired:
            process.kill()
            process.wait()

    try:
        while True:
            if cancel_check and cancel_check():
                stop_process()
                raise RuntimeError("Operation cancelled.")

            if (
                timeout
                and time.monotonic()-started > timeout
            ):
                stop_process()
                raise subprocess.TimeoutExpired(
                    cmd,
                    timeout,
                )

            try:
                line=output_queue.get(timeout=0.25)
            except queue.Empty:
                line=None

            if line is not None:
                output.append(line)

                if on_output:
                    on_output(line)

            if (
                process.poll() is not None
                and reader_finished.is_set()
                and output_queue.empty()
            ):
                break

        reader.join(timeout=1)

        result="\n".join(output).strip()

        if process.returncode != 0:
            raise RuntimeError(
                result
                or "Remote command failed."
            )

        return result

    finally:
        if process.poll() is None:
            stop_process()
        if not host.get("local"):
            ssh_context.__exit__(None,None,None)



def compose_command(compose_file,*args):
    if not compose_file:
        raise RuntimeError("Compose file is unavailable.")

    return " ".join([
        "docker",
        "compose",
        "-f",
        shlex.quote(compose_file),
        *[shlex.quote(str(arg)) for arg in args],
    ])
