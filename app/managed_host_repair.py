"""Narrow, assisted repair of existing Docker host permissions."""
def inspection_command():
    return """if docker ps -aq >/dev/null 2>&1; then
  ok=yes
  ids=$(docker ps -aq) || ok=no
  for cid in $ids; do
    files=$(docker inspect -f '{{ index .Config.Labels "com.docker.compose.project.config_files" }}' "$cid") || { ok=no; continue; }
    oldifs=$IFS; IFS=,
    for file in $files; do
      case "$file" in ""|"<no value>") continue;; esac
      test -r "$file" || ok=no
    done
    IFS=$oldifs
  done
  printf 'update_permissions=%s\\n' "$ok"
else
  printf 'update_permissions=no\\n'
fi"""


def repair_command(vmid):
    return "pct exec %d -- sh -s <<'PCC_REPAIR'\n" % int(vmid) + """set -eu
id controlcenter >/dev/null
getent group docker >/dev/null
command -v setfacl >/dev/null || { apt-get update && apt-get install -y --no-install-recommends acl; }
ids=$(docker ps -aq)
for cid in $ids; do
  files=$(docker inspect -f '{{ index .Config.Labels "com.docker.compose.project.config_files" }}' "$cid")
  oldifs=$IFS; IFS=,
  for file in $files; do
    case "$file" in ""|"<no value>") continue;; esac
    case "$file" in /*/compose.yml|/*/compose.yaml|/*/docker-compose.yml|/*/docker-compose.yaml) ;; *) echo "Unsupported Compose path" >&2; exit 2;; esac
    test -f "$file" && test ! -L "$file"
    test "$(readlink -f -- "$file")" = "$file"
    parent=$(dirname -- "$file")
    while [ "$parent" != / ]; do
      if ! runuser -u controlcenter -- test -x "$parent"; then
        printf 'Granting traversal: %s\\n' "$parent"
        setfacl -m u:controlcenter:--x "$parent"
      fi
      parent=$(dirname -- "$parent")
    done
    if ! runuser -u controlcenter -- test -r "$file"; then
      printf 'Granting Compose read: %s\\n' "$file"
      setfacl -m u:controlcenter:r-- "$file"
    fi
    runuser -u controlcenter -- test -r "$file" || { echo "Compose still unreadable: $file" >&2; exit 1; }
    printf 'Compose read OK: %s\\n' "$file"
  done
  IFS=$oldifs
done
usermod -aG docker controlcenter
runuser -u controlcenter -- docker ps -q >/dev/null || { echo "Docker access failed" >&2; exit 1; }
echo "PCC update permissions OK"
PCC_REPAIR
"""
