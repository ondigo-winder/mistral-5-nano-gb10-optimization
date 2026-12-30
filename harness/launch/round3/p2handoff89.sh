#!/bin/bash
cd $HOME/nano-arm64.XYkZ57Zv/nano-e2e-a
until [ -d nano-e2e-p2prec17a ]; do sleep 20; done
sleep 30
kill 1020525 && echo "$(date -Is) seq8 stopped after starting prec17a; seq9 takes over (it18)" >> p2seq2.log
exec bash p2seq9.sh
