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

def git_env(url, credentials=None):
    ref = repository_ref(url)
    env = {**os.environ, "GIT_TERMINAL_PROMPT": "0", "GIT_CONFIG_NOSYSTEM": "1"}
    if credentials is None and os.environ.get("PCC_DEPLOYER_CONFIG_FILE"):
        from app.deployer_git_services import credentials_for
        credentials = credentials_for(url)
    if credentials is None and credential_exists(ref):
        credentials = load_credential_secret(ref)
    if credentials:
        import base64
        value = base64.b64encode((credentials["username"] + ":" + credentials["token"]).encode()).decode()
        env.update({"GIT_CONFIG_COUNT": "2",
                    "GIT_CONFIG_KEY_0": "http." + url + ".extraHeader",
                    "GIT_CONFIG_VALUE_0": "Authorization: Basic " + value,
                    "GIT_CONFIG_KEY_1": "http.followRedirects",
                    "GIT_CONFIG_VALUE_1": "false"})
    return env
