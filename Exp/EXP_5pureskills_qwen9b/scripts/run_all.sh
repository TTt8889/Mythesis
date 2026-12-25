#!/bin/bash
set -u
BASE=/data/yaominghao/tyf/Mythesis/Exp/EXP_5pureskills_qwen9b
cd "$BASE" || exit 1
mkdir -p logs
exec >> "$BASE/logs/run.log" 2>&1
echo $$ > "$BASE/run.pid"
echo "FORMAL RUN START $(date -u +%FT%TZ)"
python3 scripts/run_formal.py
RC=$?
echo "FORMAL RUN FINISH $(date -u +%FT%TZ) rc=$RC"
echo "$RC" > "$BASE/run.rc"
