#!/bin/bash
cd $HOME/nano-arm64.XYkZ57Zv/nano-e2e-a
until [ $(grep -c "list done" p4seq.log) -ge 1 ]; do sleep 20; done
echo "$(date -Is) p4seq3.list (combinations) starts" >> p4seq.log
exec bash p4seq.sh $PWD/p4seq3.list
