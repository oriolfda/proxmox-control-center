# Disposable coordinator prototype

`default_deployer.test_coordinator.run_disposable_operation` connects the
operation journal to the isolated transaction prototype with explicit
`execute=True`. It is **not** available through PCC HTTP endpoints, CLI,
installer or any production Docker runner.

State sequence: started → staged → stopped → installed → healthy;
on failed health: rollback_started → rolled_back if rollback health passes.
An interrupted or failed rollback leaves the journal unfinished and blocks
subsequent operations. No automatic recovery is attempted.

Important limitations: this prototype is not crash-atomic, does not authenticate
the source snapshot, and does not guard against all filesystem races. The
caller must use disposable paths and a fake runner. Do not deploy to live CTs.
