"""Repository-scoped HTTPS credentials for Git subprocesses."""
import os
from hashlib import sha256
from urllib.parse import urlsplit
from app.credential_store import credential_exists, load_credential_secret

def repository_ref(url):
    parsed = urlsplit(url)
    if parsed.scheme != "https" or not parsed.hostname or parsed.username or parsed.password or parsed.query or parsed.fragment:
        raise ValueError("Use an HTTPS repository URL without credentials")
    return "credential:deployer-git/" + sha256(url.encode()).hexdigest()

def git_env(url, credentials=None, target_id=None):
    ref = repository_ref(url) if not url.startswith('ssh://') else None
    env = {**os.environ, "GIT_TERMINAL_PROMPT": "0", "GIT_CONFIG_NOSYSTEM": "1"}
    if credentials is None and os.environ.get("PCC_DEPLOYER_CONFIG_FILE"):
        from app.deployer_git_services import credentials_for
        credentials = credentials_for(url,target_id)
    if credentials is None and ref and credential_exists(ref):
        credentials = load_credential_secret(ref)
    if url.startswith('ssh://'):
        raise ValueError('SSH requires git_session')
    if credentials:
        import base64
        value = base64.b64encode((credentials["username"] + ":" + credentials["token"]).encode()).decode()
        env.update({"GIT_CONFIG_COUNT": "2",
                    "GIT_CONFIG_KEY_0": "http." + url + ".extraHeader",
                    "GIT_CONFIG_VALUE_0": "Authorization: Basic " + value,
                    "GIT_CONFIG_KEY_1": "http.followRedirects",
                    "GIT_CONFIG_VALUE_1": "false"})
    return env

from contextlib import contextmanager
import tempfile
import shlex
from pathlib import Path

@contextmanager
def git_session(url, credentials=None, target_id=None):
    if not url.startswith("ssh://"):
        yield git_env(url,credentials,target_id)
        return
    from app.deployer_git_services import origin,credentials_for
    origin(url)
    credentials=credentials or credentials_for(url,target_id)
    if not credentials or not credentials.get("private_key") or not credentials.get("known_hosts"):
        raise ValueError("SSH identity unavailable")
    with tempfile.TemporaryDirectory(prefix="pcc-git-") as directory:
        key=Path(directory)/"key"
        hosts=Path(directory)/"known_hosts"
        key.write_text(credentials["private_key"].rstrip()+"\n")
        key.chmod(0o600)
        hosts.write_text(credentials["known_hosts"].rstrip()+"\n")
        hosts.chmod(0o600)
        command=["ssh","-F","/dev/null","-i",str(key),"-o","IdentitiesOnly=yes","-o","BatchMode=yes","-o","StrictHostKeyChecking=yes","-o","UserKnownHostsFile="+str(hosts),"-o","GlobalKnownHostsFile=/dev/null"]
        yield {**os.environ,"GIT_SSH_COMMAND":shlex.join(command),"GIT_TERMINAL_PROMPT":"0","GIT_CONFIG_NOSYSTEM":"1"}
