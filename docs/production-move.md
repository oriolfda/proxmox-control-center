# Changing a Default production environment

In Projects, expand Project options on a project with an adopted main checkout.
Choose Change production environment and select a separate deployment host.
The destination needs Git, Docker Compose, flock and the existing remote worker
tools, plus an assigned Git identity with read access to main.

PCC checks that the current clean checkout matches main and installs that exact
revision using the destination Git identity. It never pushes to Git. QA can be
ahead. Prepare fresh production settings and a writable, unused directory.
Use HTTPS for secrets. Stage only where starting another instance is safe.
Workers, scheduled jobs and external side effects may start immediately.

The operation runs on the destination. Reopen the same option and select the
same environment to check progress after a disconnect. The candidate adoption
is kept outside the active inventory until explicit confirmation. An interrupted
or failed installation needs manual inspection before retrying.

Verify the new instance independently. Data, configuration, SSH keys, network
routing and backups remain separate. For PCC, complete setup and validate all
required connections before switching. Keep the existing instance available.

After confirmation, PCC checks the branch, checkout and Compose services again
and atomically replaces the production binding in the deployment config. The
active binding takes precedence over any historical first-install plan.
This changes future Default deployments only. It does not stop either instance
or change DNS, proxies or external automation.

To reverse the switch before the next release, choose the original environment
and verify the previous installation. Both installations must still be reachable,
clean and at the same main revision. This is not a data or version rollback.
