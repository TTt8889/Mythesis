#!/bin/bash
set -euo pipefail

export PIP_INDEX_URL="${PIP_INDEX_URL:-https://pypi.tuna.tsinghua.edu.cn/simple}"
export PIP_TRUSTED_HOST="${PIP_TRUSTED_HOST:-pypi.tuna.tsinghua.edu.cn}"

mkdir -p /logs/verifier

python3 -m pip install \
  --break-system-packages \
  --disable-pip-version-check \
  --no-cache-dir \
  --quiet \
  pytest==8.4.1 \
  pytest-json-ctrf==0.3.5

if python3 -m pytest \
  --ctrf /logs/verifier/ctrf.json \
  /verifier/test_outputs.py \
  -rA \
  -v
then
  echo 1 > /logs/verifier/reward.txt
else
  echo 0 > /logs/verifier/reward.txt
fi
