#!/usr/bin/env bash
# Runs the full matrix: designs A and B on Sonnet, three runs each; B on Opus once;
# then B with the one change (sibling paragraphs on each read) on Sonnet, three runs.
set -u
cd "$(dirname "$0")/.."
for r in 1 2 3; do
  python -I pipeline/run_eval.py --design A --model claude-sonnet-5-5 --run $r --workers 5 &
  python -I pipeline/run_eval.py --design B --model claude-sonnet-5-5 --run $r --workers 5 &
  wait
done
python -I pipeline/run_eval.py --design B --model claude-opus-5-5 --run 1 --workers 6
for r in 1 2 3; do
  python -I pipeline/run_eval.py --design B --model claude-sonnet-5-5 --run $r --workers 5 --siblings --tag=-sib
done
