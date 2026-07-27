#!/usr/bin/env bash
# Setup script for ecom-agent on Termux (also works on plain Linux).
set -euo pipefail

cd "$(dirname "$0")"

echo "==> Checking python"
command -v python3 >/dev/null 2>&1 || { echo "python3 not found. Run: pkg install python"; exit 1; }

echo "==> Creating virtualenv"
python3 -m venv .venv

echo "==> Installing dependencies"
./.venv/bin/pip install --quiet --upgrade pip
./.venv/bin/pip install --quiet -r requirements.txt

if [ ! -f config.yaml ]; then
  echo "==> Writing config.yaml from example"
  cp config.example.yaml config.yaml
else
  echo "==> config.yaml already exists, leaving it alone"
fi

mkdir -p data/outbox

echo "==> Initialising database"
./.venv/bin/python -m agent status >/dev/null

cat <<'EOF'

Done.

Next:
  nano config.yaml            # set your niche and min_margin_pct
  source .venv/bin/activate
  python -m agent status

Remember: daily_spend_cap is 0 by default. The agent cannot spend money
until you raise it on purpose.
EOF
