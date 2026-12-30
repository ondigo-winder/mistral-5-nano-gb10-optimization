#!/bin/bash
cd $HOME/nano-arm64.XYkZ57Zv/nano-e2e-a
until [ $(grep -c "list done" p4seq.log) -ge 2 ]; do sleep 20; done
echo "$(date -Is) p4seq4.list (full benchmark with s-c1 / p-c1) starts" >> p4seq.log
exec bash p4seq.sh $PWD/p4seq4.list
