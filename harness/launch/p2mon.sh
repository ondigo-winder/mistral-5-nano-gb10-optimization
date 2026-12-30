#!/bin/bash
# Read-only status of a phase-2 run on this node.
cd "$HOME/nano-arm64.XYkZ57Zv"
name=$1; n=${2:-6}
d=nano-e2e-a/$name
p(){ podman --root "$PWD/store" --runroot "$XDG_RUNTIME_DIR/nano-Xkv01" --storage-driver overlay --events-backend=file "$@"; }
cid=$(cat $d/cid 2>/dev/null)
echo "$(hostname) unit=$(systemctl --user is-active p2-$name) resv=$(systemctl --user is-active nano-e2e-a) done=$(ls $d/out 2>/dev/null | grep -c '^done') fail=$(cat $d/out/done* 2>/dev/null | grep -c 1) files=$(ls $d/out 2>/dev/null | wc -l) mem=$(awk '/MemAvailable/{print int($2/1048576)}' /proc/meminfo)G gpu=$(tail -1 $d/gpu.csv 2>/dev/null)"
[ -n "$cid" ] && p logs "$cid" 2>&1 | grep -E "READY|PRIMED|CHAPTER|CHECKED|CAPACITY|NATURAL|SWEEP|OVER|CODEINDEX|Traceback|Error|OPT" | grep -v Duplicate | tail -$n | cut -c1-160
