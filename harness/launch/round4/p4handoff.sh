#!/bin/bash
cd $HOME/nano-arm64.XYkZ57Zv/nano-e2e-a
until [ -d nano-e2e-p4-p-dcp4 ]; do sleep 20; done
sleep 30
kill 2495755 && echo "$(date -Is) p4seq stopped after starting p-dcp4; p4seq2.list (variants on DCP4) takes over" >> p4seq.log
until [ -f nano-e2e-p4-p-dcp4/exit ]; do sleep 20; done
exec bash p4seq.sh $PWD/p4seq2.list
