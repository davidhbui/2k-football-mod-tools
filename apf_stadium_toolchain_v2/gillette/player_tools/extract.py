"""Re-extract the player SCNEs from the test folder's global.iff into /tmp/gs (wiped by the sandbox sometimes)."""
import sys
from pathlib import Path
HERE = Path(__file__).resolve().parent
sys.path[:0] = [str(HERE.parent.parent / 'tc/apf_stadium_toolchain/tools'), str(HERE.parent.parent / 'tc/apf_stadium_toolchain'), str(HERE.parent)]
import apf_pkg_build as B
Path('/tmp/gs').mkdir(exist_ok=True)
e, rec, raw, blocks = B.read_source(Path('/sessions/affectionate-busy-carson/mnt/test folder/0A'), 'global.iff')
for s in ('player', 'player_lo', 'hi_head', 'helmet_00'):
    try:
        b, o, ln = B.part_location(rec, s, 'SCNE', 0); open(f'/tmp/gs/{s}.scne', 'wb').write(blocks[b][o:o + ln]); print(s, ln)
    except Exception as ex:
        print(s, 'skip', ex)
