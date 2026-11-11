# Durable operation path evidence

The disposable coordinator writes a private, exclusive, fsynced per-operation manifest containing the exact destination, staging and backup paths before calling the runner's stop method. The manifest is read-only evidence tied to operation ID and SHA, not permission to mutate any path. A crash before manifest creation leaves a started journal entry and no manifest, requiring manual inspection. No automatic recovery or production deployment is enabled.
