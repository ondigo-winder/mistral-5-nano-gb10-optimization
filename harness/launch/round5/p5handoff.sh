#!/bin/bash
cd $HOME/nano-arm64.XYkZ57Zv/nano-e2e-a
until grep -q "list done" p5seq.log; do sleep 20; done
exec bash p5seq.sh $PWD/p5seq2.list
