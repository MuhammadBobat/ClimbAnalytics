#!/usr/bin/env bash
# Run a command with the network blocked (job 9, DECISIONS.md D-100). Test tooling only.
#   app/tests/offline/no_network.sh <command> [args...]
# Two layers: (1) on macOS, sandbox-exec with no_network.sb refuses every outgoing connection except to this computer, for
# the command and everything it starts (ffmpeg included); (2) netguard/sitecustomize.py, put on PYTHONPATH, refuses and
# logs every Python attempt to reach another host, in the file named by CA_NET_GUARD_LOG.
set -euo pipefail
here="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
export PYTHONPATH="$here/netguard${PYTHONPATH:+:$PYTHONPATH}"
export CA_NET_GUARD_LOG="${CA_NET_GUARD_LOG:-${TMPDIR:-/tmp}/ca-net-guard.log}"
if command -v sandbox-exec >/dev/null 2>&1 && [ "${CA_NO_SANDBOX:-0}" != "1" ]; then
  exec sandbox-exec -f "$here/no_network.sb" "$@"
fi
echo "no_network.sh: sandbox-exec not available; only the Python guard is on" >&2
exec "$@"
