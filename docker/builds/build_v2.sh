#!/bin/bash
set -u
cd /data/yaominghao/tyf/Mythesis
tasks=(
  3d-scan-calc
  court-form-filling
  lab-unit-harmonization
  manufacturing-codebook-normalization
  offer-letter-generator
  pddl-airport-planning
  pddl-tpp-planning
  weighted-gdp-calc
)
status=docker/builds/build_v2_status.log
: > "$status"
for t in "${tasks[@]}"; do
  echo "[$(date -Is)] start $t" | tee -a "$status"
  if [ "$t" = "3d-scan-calc" ]; then ctx="Task/$t/environment"; else ctx="docker/builds/$t"; fi
  if ./docker/docker build -t "mythesis/$t:clean-v2" -f "docker/builds/$t/Dockerfile.v2" "$ctx" > "docker/builds/$t/build_v2.log" 2>&1; then
    echo "[$(date -Is)] OK $t" | tee -a "$status"
  else
    rc=$?
    echo "[$(date -Is)] FAIL $t rc=$rc (see docker/builds/$t/build_v2.log)" | tee -a "$status"
  fi
done
echo "[$(date -Is)] ALL_DONE" | tee -a "$status"
