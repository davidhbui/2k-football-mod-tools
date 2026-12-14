"""module paths + data locations, relative to this toolchain checkout (works in the Linux VM and on the Mac)"""
import os, sys
from pathlib import Path
HERE = Path(__file__).resolve().parent; TC2 = HERE.parent
GIL = TC2 / 'gillette'
for p in (GIL, GIL / 'player_tools', TC2 / 'tc/apf_stadium_toolchain/tools', TC2 / 'tc/apf_stadium_toolchain', HERE):
    if str(p) not in sys.path: sys.path.insert(0, str(p))
def _first(*c):
    for x in c:
        x = Path(os.path.expanduser(x))
        if x.exists(): return x
    return Path(os.path.expanduser(c[0]))
TEX = _first('~/Downloads/2k8Textures', '~/mnt/Downloads/2k8Textures')            # xbox_digit_patch, build_xbox_gallery
if str(TEX) not in sys.path: sys.path.append(str(TEX))
GAME = Path(os.environ.get('APF_GAME') or _first('~/Downloads/PC Handheld/NFL Games/test folder', '~/mnt/Downloads/PC Handheld/NFL Games/test folder'))
IDX = GAME / '0A'
CACHE = TEX / '_work' / 'unif_cache'
os.environ.setdefault('APF_H7A_BIN', os.path.expanduser('~/.cache/apf_tools/h7a'))   # compressor, compiled on first use
