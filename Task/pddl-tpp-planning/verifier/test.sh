#!/bin/bash

# Use this file to install test dependencies and run the tests.
# It will be copied to /verifier/test.sh and run from the working directory.

export PIP_INDEX_URL="${PIP_INDEX_URL:-https://pypi.tuna.tsinghua.edu.cn/simple}"
export PIP_TRUSTED_HOST="${PIP_TRUSTED_HOST:-pypi.tuna.tsinghua.edu.cn}"

# Ensure logs directory exists
mkdir -p /logs/verifier

# CTRF produces a standard test report in JSON format which is useful for logging.
python3 -m pip install \
  --break-system-packages \
  --disable-pip-version-check \
  --no-cache-dir \
  --quiet \
  numpy==2.4.1 \
  unified_planning==1.3.0 \
  up-pyperplan==1.1.0 \
  pytest==8.4.1 \
  pytest-json-ctrf==0.3.5

python3 -m pytest \
  --ctrf /logs/verifier/ctrf.json \
  /verifier/test_outputs.py \
  -rA \
  -v

PYTEST_EXIT_CODE=$?

if [ $PYTEST_EXIT_CODE -eq 0 ]; then
  echo 1 > /logs/verifier/reward.txt
else
  echo 0 > /logs/verifier/reward.txt
fi
