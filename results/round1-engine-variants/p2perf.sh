#!/bin/bash
# Phase-2 performance-variant starter. Same launcher and guards as p2start.sh; perf tasks from p2perf/.
set -euo pipefail
umask 077
B=$HOME/nano-arm64.XYkZ57Zv/nano-e2e-a
name=$1; tasks=${2:-"1 2"}
[[ "$name" =~ ^nano-e2e-p2v-[a-z0-9-]+$ ]]
test -f "$B/$name.py"; test ! -e "$B/$name"
systemd-run --user --unit="p2-$name" --description="GB10 phase-2 perf variant $name" bash "$B/nano-e2e-p2.sh" "$name" >/dev/null
for i in $(seq 120); do [ -d "$B/$name/in" ] && [ -f "$B/$name/in/engine.py" ] && break; sleep 1; done
d=$B/$name/in
put(){ cp "$1" "$d/.$2.tmp"; mv "$d/.$2.tmp" "$d/$2"; }
put "$B/nano-e2e-ver2/in/real.gz" real.gz
put "$B/nano-e2e-ver2/in/code.gz" code.gz
printf 'perf\n' > "$d/.profile.tmp"; mv "$d/.profile.tmp" "$d/profile.txt"
for f in "$B"/p2src/*.py; do b=$(basename "$f"); [[ "$b" =~ ^task[0-9]+\.py$ ]] || put "$f" "$b"; done
for n in $tasks; do put "$B/p2perf/task$n.py" "task$n.py"; done
put "$B/p2perf/task0.py" task0.py
: > "$d/.finish.tmp"; mv "$d/.finish.tmp" "$d/finish"
(cd "$d" && sha256sum $(ls | sort) ) > "$B/$name.inputs.sha256"
echo "$(hostname) started $name tasks=0 $tasks $(sha256sum "$B/$name.inputs.sha256" | cut -c1-16)"
