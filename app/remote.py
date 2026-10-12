import shlex
import subprocess

from app.site_config import SITE_CONFIG

SSH_KEY=SITE_CONFIG.provider_config("docker").get(
    "ssh_key_path",
    "/root/.ssh/controlcenter_ed25519",
)


def run(host,command,timeout=15,input_text=None):
    if not host:
        raise RuntimeError("Host metadata is unavailable.")

    if host.get("local"):
        cmd=["sh","-lc",command]
    else:
        ip=host.get("ip")
        if not ip:
            raise RuntimeError("Host IP is unavailable.")

        cmd=[
            "ssh",
            "-i",SSH_KEY,
            "-o","BatchMode=yes",
            "-o","ConnectTimeout=3",
            "-o","StrictHostKeyChecking=yes",
            "-o","UpdateHostKeys=no",
            f"controlcenter@{ip}",
            command,
        ]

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

        cmd=[
            "ssh",
            "-i",SSH_KEY,
            "-o","BatchMode=yes",
            "-o","ConnectTimeout=3",
            "-o","StrictHostKeyChecking=yes",
            "-o","UpdateHostKeys=no",
            f"controlcenter@{ip}",
            command,
        ]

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
