#!/bin/bash
cd "$(dirname "$0")"
export OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 MKL_NUM_THREADS=1
for i in 0 1 2 3 4; do
 (python "$1.py" "$i" 5 > "$1$i.log" 2>&1; echo $? > "$1$i.status") &
done
wait
cat "$1"?.status
