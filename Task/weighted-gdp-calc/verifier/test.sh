#!/bin/bash

# Use this file to install test dependencies and run the tests.
# It will be copied to /verifier/test.sh and run from the working directory.

# Don't use set -e so we can capture pytest exit code
export PIP_INDEX_URL="${PIP_INDEX_URL:-https://pypi.tuna.tsinghua.edu.cn/simple}"
export PIP_TRUSTED_HOST="${PIP_TRUSTED_HOST:-pypi.tuna.tsinghua.edu.cn}"

# Recalculate formulas using gnumeric (ssconvert) - export to CSV only
# NOTE: Do NOT replace original xlsx with ssconvert output - it destroys formatting
if [ -f "/root/gdp.xlsx" ]; then
    echo "Evaluating Excel formulas with gnumeric..."
    cd /root

    # Export CSV with calculated values for test verification
    ssconvert -S /root/gdp.xlsx /root/sheet.csv 2>/dev/null || true

    echo "Formula evaluation complete."
fi

# Ensure logs directory exists
mkdir -p /logs/verifier

# CTRF produces a standard test report in JSON format which is useful for logging.
cd /root
python3 -m pip install \
  --break-system-packages \
  --disable-pip-version-check \
  --no-cache-dir \
  --quiet \
  pytest==8.4.1 \
  pytest-json-ctrf==0.3.5 \
  openpyxl==3.1.5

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

# Copy artifacts for debugging
if [ -f "/root/gdp.xlsx" ]; then
  cp /root/gdp.xlsx /logs/verifier/gdp_modified.xlsx
fi
# Copy CSV files
cp /root/sheet.csv.* /logs/verifier/ 2>/dev/null || true

exit 0
