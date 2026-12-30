#!/bin/bash
# Round-5 agent platform-workload starter (p2start.sh with launcher nano-e2e-p4.sh, sources p5src/, PAR always on): launches the validated four-rank launcher for one rank and feeds identical inputs atomically.
set -euo pipefail
umask 077
B=$HOME/nano-arm64.XYkZ57Zv/nano-e2e-a
name=$1; prof=$2
[[ "$name" =~ ^nano-e2e-p5-[a-z0-9-]+$ && "$prof" =~ ^(precision|speed)$ ]]
test ! -e "$B/$name"
systemd-run --user --unit="p2-$name" --description="GB10 phase-2 run $name" bash "$B/nano-e2e-p4.sh" "$name" >/dev/null
for i in $(seq 120); do [ -d "$B/$name/in" ] && [ -f "$B/$name/in/engine.py" ] && break; sleep 1; done
d=$B/$name/in
put(){ cp "$1" "$d/.$2.tmp"; mv "$d/.$2.tmp" "$d/$2"; }
put "$B/nano-e2e-ver2/in/real.gz" real.gz
put "$B/nano-e2e-ver2/in/code.gz" code.gz
printf '%s\n' "$prof" > "$d/.profile.tmp"; mv "$d/.profile.tmp" "$d/profile.txt"
for f in "$B"/p5src/*.py; do b=$(basename "$f"); [[ "$b" =~ ^task[0-9]+\.py$ ]] || put "$f" "$b"; done
for n in ${TASKS:-1 2 3 4 5 6 7 8 9}; do put "$B/p5src/task$n.py" "task$n.py"; done
for n in 1 2 3 4 5 6 7 8 9; do [ -e "$d/task$n.py" ] || { printf "print(\"SKIP task%s\",flush=True)\n" $n > "$d/.skip.tmp"; mv "$d/.skip.tmp" "$d/task$n.py"; }; done
: > "$d/par.on"
put "$B/p5src/task0.py" task0.py
: > "$d/.finish.tmp"; mv "$d/.finish.tmp" "$d/finish"
(cd "$d" && sha256sum $(ls | sort) ) > "$B/$name.inputs.sha256"
echo "$(hostname) started $name $(sha256sum "$B/$name.inputs.sha256" | cut -c1-16)"
