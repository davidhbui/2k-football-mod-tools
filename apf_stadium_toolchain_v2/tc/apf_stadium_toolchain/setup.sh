#!/bin/bash
# One-time setup of a working copy of the APF 2K8 stadium toolchain (Linux workspace).
#   APF_SCAN = the Stadium Kit's scan folder (staged from the user's computer); default below.
set -e
cd "$(dirname "$0")"
SCAN="${APF_SCAN:-/mnt/user-data/uploads/APF Stadiums/Stadium Kit/scan}"
[ -f "$SCAN/outer_0258/stadium.SCNE.part0.bin" ] || { echo "missing $SCAN/outer_0258 (stage the scan folder first)"; exit 1; }
mkdir -p v258
ln -sf "$SCAN/outer_0258/stadium.SCNE.part0.bin" v258/part-00.bin      # Landmark Coliseum stadium SCNE (system part)
ln -sf "$SCAN/outer_0258/stadium.SCNE.part1.bin" v258/part-01.bin      # its texture part (block 1)
for f in data/*; do ln -sf "$f" .; done                                  # texture blocks, StdS, roster, night ground map
mkdir -p /tmp/claude-0
cp templates/viewer_wm_template.html templates/sb_atlas.png /tmp/claude-0/
pip install --break-system-packages -q numpy pillow matplotlib 2>/dev/null || true
echo "toolchain ready in $(pwd)"
