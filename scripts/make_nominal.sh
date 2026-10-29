#!/bin/bash

CURRENTDIR=$(dirname $0)
cd $CURRENTDIR/../firmware/

python3 ../scripts/preproc.py $* < main.mtl > "../nominal.mtl"
