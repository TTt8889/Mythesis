#!/bin/bash
set -u
cd /data/yaominghao/tyf/Mythesis
tasks=(court-form-filling lab-unit-harmonization manufacturing-codebook-normalization offer-letter-generator pddl-airport-planning pddl-tpp-planning weighted-gdp-calc)
status=docker/builds/build_v3_status.log
: > "$status"
for t in "${tasks[@]}"; do
  echo "[$(date -Is)] start $t" | tee -a "$status"
  if ./docker/docker build -t "mythesis/$t:clean-v3" -f "docker/builds/$t/Dockerfile.v3" "docker/builds/$t" > "docker/builds/$t/build_v3.log" 2>&1; then
    echo "[$(date -Is)] OK $t" | tee -a "$status"
  else
    rc=$?
    echo "[$(date -Is)] FAIL $t rc=$rc (see docker/builds/$t/build_v3.log)" | tee -a "$status"
  fi
done
echo "[$(date -Is)] ALL_DONE" | tee -a "$status"
