# Journal write hardening

Operation journal writes now reject pre-existing hard links, symlinks, unsafe
permissions and non-regular files before appending. New files are created
exclusively with private permissions; their directory entry is fsynced after
the first event. This closes a gap where read-side checks rejected hard links
but write-side checks could still append to them.

This is **not** full crash-safe deployment or automatic recovery. The journal
still requires future work on transaction-wide locking and filesystem
reconciliation. No real deployment endpoint or Docker execution is enabled.
