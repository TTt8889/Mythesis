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
status=docker/builds/build_status.log
: > "$status"
for t in "${tasks[@]}"; do
  echo "[$(date -Is)] start $t" | tee -a "$status"
  if ./docker/docker build -t "mythesis/$t:clean-v1" -f "docker/builds/$t/Dockerfile" "Task/$t/environment" > "docker/builds/$t/build.log" 2>&1; then
    echo "[$(date -Is)] OK $t" | tee -a "$status"
  else
    rc=$?
    echo "[$(date -Is)] FAIL $t rc=$rc (see docker/builds/$t/build.log)" | tee -a "$status"
  fi
done
echo "[$(date -Is)] ALL_DONE" | tee -a "$status"
