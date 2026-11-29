"""Initialize persistent Default Deployer storage before starting PCC."""
import json
import os
from pathlib import Path
import tempfile

from default_deployer.safety import safe_state_root


def initialize(config_path, state_root, sandbox_root):
    config = Path(config_path)
    safe_state_root(config.parent, create=True)
    safe_state_root(state_root, create=True)
    safe_state_root(sandbox_root, create=True)
    if config.is_symlink():
        raise ValueError("Deployer config must not be a symlink")
    if config.exists():
        if not config.is_file():
            raise ValueError("Deployer config must be a file")
        return
    fd, temporary = tempfile.mkstemp(prefix=".config-", dir=config.parent)
    try:
        with os.fdopen(fd, "w", encoding="utf-8") as stream:
            json.dump({"schema_version": 1, "targets": [], "projects": []}, stream)
            stream.write("\n")
        try:
            os.link(temporary, config)
        except FileExistsError:
            pass
    finally:
        os.unlink(temporary)


def main():
    initialize(os.environ["PCC_DEPLOYER_CONFIG_FILE"],
               os.environ["PCC_DEPLOYER_STATE_ROOT"],
               os.environ["PCC_QA_TEST_SANDBOX_ROOT"])
    os.execvp("uvicorn", ["uvicorn", "app.main:app", "--host", "0.0.0.0", "--port", "8080"])


if __name__ == "__main__":
    main()
