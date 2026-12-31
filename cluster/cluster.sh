#!/usr/bin/env bash
# Runs the cluster from this PC. Usage: cluster.sh start|stop|status
#   MACS              SSH names of the Macs set up with install-mac.sh
#   EXO_MODELS_DIR    where this PC keeps the models it shares with them
set -u
here=$(cd "$(dirname "$0")" && pwd)
read -ra macs <<<"${MACS:-macmini macbook}"
export EXO_DEFAULT_MODELS_DIR=${EXO_MODELS_DIR:-/mnt/DATAGORKY/exo-models}
log=${XDG_STATE_HOME:-$HOME/.local/state}/exo-node.log
service='gui/$(id -u)/org.exo.node'

each_mac() {
  local jobs=()
  for mac in "${macs[@]}"; do ssh -o ConnectTimeout=5 "$mac" "$1" & jobs+=($!); done
  wait "${jobs[@]}"
}

case "${1:-}" in
  start)
    if [ ! -d "$EXO_DEFAULT_MODELS_DIR" ]; then
      echo "$EXO_DEFAULT_MODELS_DIR isn't there: is the disk mounted?"; exit 1
    fi
    pgrep -f "$(dirname "$here")/.venv/bin/exo" >/dev/null ||
      setsid "$here/start-node.sh" >"$log" 2>&1 </dev/null &
    each_mac "launchctl kickstart $service" ;;
  stop)
    pkill -INT -f "$(dirname "$here")/.venv/bin/exo"
    each_mac "launchctl kill INT $service" ;;
  status)
    state=$(curl -sf -m 5 http://localhost:52415/state) ||
      { echo "exo is not answering on this PC"; exit 1; }
    python3 -c '
import json, sys
state = json.load(sys.stdin)
for node, who in state["nodeIdentities"].items():
    memory = state["nodeMemory"].get(node, {}).get("ramAvailable", {}).get("inBytes", 0)
    print(node[:8], who.get("friendlyName"), who.get("chipId"), f"{memory / 1e9:.1f} GB free")
' <<<"$state" ;;
  *) echo "usage: $0 start|stop|status"; exit 2 ;;
esac
