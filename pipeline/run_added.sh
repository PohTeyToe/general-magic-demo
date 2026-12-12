#!/usr/bin/env bash
# Runs the 4 near-miss questions added in review round 1 (N01 to N04) on the main configurations.
# Writes data/traces/<label>.added.json. follow_reference returns whole sections from this run on.
set -u
cd "$(dirname "$0")/.."
for r in 1 2 3; do
  python -I pipeline/run_eval.py --added --design A --model claude-sonnet-5-5 --run $r --workers 4 &
  python -I pipeline/run_eval.py --added --design B --model claude-sonnet-5-5 --run $r --workers 4 &
done
python -I pipeline/run_eval.py --added --design B --model claude-opus-5-5 --run 1 --workers 4 &
wait
