# Transaction-scoped binding lock (disposable coordinator)

The disposable test coordinator now acquires the binding flock before writing
the first journal event and holds it through staging, runner calls, rollback,
and the terminal event. Internal journal append is used only while this lock
is held; public append still acquires its own lock.

A crash releases the OS flock but leaves a non-terminal operation journal,
blocking a new operation until operator-guided recovery is implemented.
This is a prototype only: no production runner, remote endpoint, or automatic
reconciliation is enabled. Filesystem operations are not crash-atomic.
