#!/usr/bin/env sh
set -eu
cd "$(dirname "$0")"
python3 app.py --demo --output output
