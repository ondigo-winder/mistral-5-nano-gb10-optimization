#!/bin/bash
# Phase-2 iteration-5 runs back to back from GB10-01 (ring_key ssh to all nodes). Stops on any failure.
B=$HOME/nano-arm64.XYkZ57Zv/nano-e2e-a
log=$B/p2seq2.log
idle(){ for h in 101 102 103 104; do ssh -n -o BatchMode=yes 192.0.2.$h "systemctl --user is-active --quiet p2-$1" && return 1; done; return 0; }
ok(){ for h in 101 102 103 104; do [ "$(ssh -n -o BatchMode=yes 192.0.2.$h "cat $B/$1/exit 2>/dev/null")" = 0 ] || return 1; done; }
prev=nano-e2e-p2prec18b
until [ -d $B/nano-e2e-p2prec18b ]; do sleep 30; done; sleep 120
swapped=0
while read -r name prof par tasks; do
  [ -z "$name" ] && continue
  if [ -n "$prev" ]; then until idle $prev; do sleep 20; done; ok $prev || { echo "$(date -Is) $prev not exit 0 on all ranks: stop" >> $log; exit 1; }; fi
  if [ $swapped = 0 ]; then for h in 101 102 103 104; do ssh -n -o BatchMode=yes 192.0.2.$h "cd $B && test -d p2src-it19 && test ! -e p2src-it18x && mv p2src p2src-it18x && cp -a p2src-it19 p2src" || { echo "$(date -Is) swap to it13 failed on $h" >> $log; exit 1; }; done; echo "$(date -Is) p2src -> it19" >> $log; swapped=1; fi
  for h in 104 103 102 101; do
    ssh -n -o BatchMode=yes 192.0.2.$h "test -z \"\$(nvidia-smi --query-compute-apps=pid --format=csv,noheader)\" && test -z \"\$(docker ps -q)\" && systemctl --user is-active --quiet nano-e2e-a && PAR=$par TASKS='$tasks' nohup setsid $B/p2start.sh $name $prof > $B/p2start-$name.log 2>&1 < /dev/null &" || { echo "$(date -Is) start $name failed on $h" >> $log; exit 1; }
    sleep 3
  done
  echo "$(date -Is) started $name $prof par=$par tasks=$tasks" >> $log
  prev=$name; sleep 60
done < $B/p2seq10.list
until idle $prev; do sleep 20; done
echo "$(date -Is) all runs finished (last $prev exit ok: $(ok $prev && echo yes || echo no))" >> $log
