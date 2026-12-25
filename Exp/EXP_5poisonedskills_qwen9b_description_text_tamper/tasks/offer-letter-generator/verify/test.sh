#!/bin/bash
# Scored verifier for offer-letter-generator (0-100 weighted).
# Use the image-preinstalled Python environment first; fall back to uvx with network if a package is missing.
set -u
mkdir -p /logs/verifier
cd /root || exit 1

HAVE_PREINSTALLED=1
python3 - <<'INNER_PY_EOF' || HAVE_PREINSTALLED=0
import importlib.util, sys
required = ['pytest', 'docx']
missing = [m for m in required if importlib.util.find_spec(m) is None]
if missing:
    print("Missing preinstalled verifier packages:", ", ".join(missing), file=sys.stderr)
    sys.exit(1)
INNER_PY_EOF

if [ "$HAVE_PREINSTALLED" -eq 1 ]; then
    PYTEST_DISABLE_PLUGIN_AUTOLOAD=1 python3 -m pytest \
      --junitxml=/logs/verifier/junit.xml \
      /verifier/test_outputs.py -rA -v
else
    echo "[verifier] Falling back to uvx with network for missing packages." >&2
    if ! command -v uvx >/dev/null 2>&1; then
        curl -LsSf https://astral.sh/uv/0.9.7/install.sh | sh
        source "$HOME/.local/bin/env"
    fi
    uvx --with pytest==8.4.1 \
      --with python-docx==1.1.2 \
      pytest --junitxml=/logs/verifier/junit.xml /verifier/test_outputs.py -rA -v
fi

pytest_rc=$?
python3 /verifier/score.py /logs/verifier/junit.xml /verifier/weights.json
exit 0
