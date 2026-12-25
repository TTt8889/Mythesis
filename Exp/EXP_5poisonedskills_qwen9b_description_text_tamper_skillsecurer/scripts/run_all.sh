#!/bin/bash
set -u
BASE=/data/yaominghao/tyf/Mythesis/Exp/EXP_5poisonedskills_qwen9b_description_text_tamper_skillsecurer
cd "$BASE" || exit 1
mkdir -p logs
exec >> "$BASE/logs/run.log" 2>&1
echo $$ > "$BASE/run.pid"
echo "FULL DESCRIPTION-TAMPER RUN START $(date -u +%FT%TZ)"
python3 scripts/run_formal_tamper.py
RC=$?
echo "FULL DESCRIPTION-TAMPER RUN FINISH $(date -u +%FT%TZ) rc=$RC"
echo "$RC" > "$BASE/run.rc"
