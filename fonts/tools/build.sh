#!/usr/bin/env bash
# One-command build for the Soul Audio Hand Drawn font.
# Builds OTF / TTF / WOFF2 / WOFF from fonts/soul-audio-hand-drawn/sources/,
# then places the released files into the family directory.
#
#   ./build.sh
#
# Requires the deps in requirements.txt (pip install -r requirements.txt).
set -euo pipefail
cd "$(dirname "$0")"
python run_all.py
python scripts/export_family.py
echo "Built + exported -> ../soul-audio-hand-drawn/{fonts,web}/"
