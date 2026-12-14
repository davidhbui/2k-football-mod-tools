#!/bin/bash
# One-time setup of the APF 2K8 stadium toolchain v2 (Cleveland + Soldier Field pipelines) in a Linux workspace.
# Unzip apf_stadium_toolchain_v2.zip into /home/claude (the scripts use /home/claude/{tc,sfgame,sf,d248,ext}),
# stage the Stadium Kit's scan folder (see README), then run:  bash /home/claude/setup_all.sh
set -e
cd /home/claude
SCAN="${APF_SCAN:-/mnt/user-data/uploads/APF Stadiums/Stadium Kit/scan}"
pip install --break-system-packages -q numpy pillow scipy matplotlib 2>/dev/null || true
# native helpers (face-orientation vote rasterizer, check-render rasterizer)
gcc -O2 -shared -fPIC -o sfgame/libraster.so sfgame/raster.c
gcc -O2 -shared -fPIC -o ext/libraster2.so ext/raster2.c
mkdir -p /tmp/claude-0
# Cleveland toolchain: links Landmark's SCNE (outer_0258) if it was staged; Soldier only needs the code
if [ -f "$SCAN/outer_0258/stadium.SCNE.part0.bin" ]; then bash tc/apf_stadium_toolchain/setup.sh; else
  echo "outer_0258 not staged: Cleveland rebuilds unavailable (Soldier is fine)"; fi
# Metro texture PNGs (decoded from the user's own scan, used for alpha checks and tint calibration; never shipped)
[ -f "$SCAN/outer_0248/stadium.SCNE.part0.bin" ] || { echo "missing $SCAN/outer_0248 (stage the scan folder first)"; exit 1; }
mkdir -p d248/tex && python3 d248/dumptex.py > /dev/null
echo "toolchain v2 ready: python3 /home/claude/sfgame/build_sf.py sfNN 'what changed'"
