#!/bin/bash
# Round-5 sequencer on GB10-01: runs p5seq.list lines "name profile timeout_min tasks..." one after another.
# A run that fails is recorded and the next one starts (variants may be unsupported); a run whose ranks
# disagree (some exited, others still running after 3 min) or that exceeds its timeout is stopped on all nodes.
B=$HOME/nano-arm64.XYkZ57Zv/nano-e2e-a
list=${1:-$B/p5seq.list}; log=$B/p5seq.log
S(){ ssh -n -o BatchMode=yes 192.0.2.$1 "$2"; }
free(){ for h in 101 102 103 104; do S $h "test -z \"\$(nvidia-smi --query-compute-apps=pid --format=csv,noheader)\" && test -z \"\$(docker ps -q)\" && systemctl --user is-active --quiet nano-e2e-a && ! systemctl --user list-units --no-legend 'p2-*' | grep -q running" || return 1; done; }
mapfile -t L < "$list"
for line in "${L[@]}"; do
  read -r name prof tmo tasks <<< "$line"; [ -z "$name" ] && continue
  for i in $(seq 60); do free && break; sleep 10; done
  free || { echo "$(date -Is) $name: nodes not free, stop" >> $log; exit 1; }
  for h in 104 103 102 101; do
    S $h "TASKS='$tasks' nohup setsid $B/p5start.sh $name $prof > $B/p5start-$name.log 2>&1 < /dev/null &" || { echo "$(date -Is) start $name failed on $h" >> $log; }
    sleep 3
  done
  echo "$(date -Is) started $name $prof tasks=$tasks timeout=${tmo}m" >> $log
  t0=$(date +%s); first=0; verdict=""
  while :; do
    sleep 20
    n=0; rcs=""
    for h in 101 102 103 104; do rc=$(S $h "cat $B/$name/exit 2>/dev/null"); [ -n "$rc" ] && { n=$((n+1)); rcs="$rcs$h:$rc "; }; done
    now=$(date +%s)
    if [ $n = 4 ]; then verdict="finished $rcs"; break; fi
    if [ $n -gt 0 ] && [ $first = 0 ]; then first=$now; fi
    act=0; for h in 101 102 103 104; do S $h "systemctl --user is-active --quiet p2-$name" && act=$((act+1)); done
    if [ $act = 0 ]; then verdict="ended without exit files ($n) $rcs"; break; fi
    if [ $first -gt 0 ] && [ $((now-first)) -gt 180 ]; then verdict="ranks disagree $rcs: stopped"; for h in 101 102 103 104; do S $h "$B/p4kill.sh $name"; done; break; fi
    if [ $((now-t0)) -gt $((tmo*60)) ]; then verdict="timeout ${tmo}m $rcs: stopped"; for h in 101 102 103 104; do S $h "$B/p4kill.sh $name"; done; break; fi
  done
  echo "$(date -Is) $name: $verdict after $(( ($(date +%s)-t0)/60 ))m" >> $log
  sleep 30
done
echo "$(date -Is) list done" >> $log
