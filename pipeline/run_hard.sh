#!/usr/bin/env bash
# Runs the 10 hard declines (data/hard.json, written 2026-12-13) on the same configurations as the near misses.
# Writes data/traces_hard/<label>.hard.json. Same system prompt, schema and tools as every other run.
set -u
cd "$(dirname "$0")/.."
for r in 1 2 3; do
  python -I pipeline/run_eval.py --hard --design A --model claude-sonnet-5-5 --run $r --workers 4 &
  python -I pipeline/run_eval.py --hard --design B --model claude-sonnet-5-5 --run $r --workers 4 &
done
python -I pipeline/run_eval.py --hard --design B --model claude-opus-5-5 --run 1 --workers 4 &
wait
