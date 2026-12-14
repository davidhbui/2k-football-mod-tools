"""Head ids per player from the user's current_xbox_roster.ROS (4-byte prefix + ROST).  Player record +0x08 u16 =
play-by-play name id, +0x0A u16 = face/hair head id (player_head_id_NNNN.iff).  Writes /tmp/gs/heads.json,
cur_players.npy, cur_names.json.  python3 roster_heads.py [Last] ..."""
import sys, struct, json, zlib
from pathlib import Path
sys.path[:0] = ['.', '../tc/apf_stadium_toolchain/tools', '/sessions/affectionate-busy-carson/mnt/apf2k8-mod-studio-0.1.0-alpha.54-20260805/tools']
import datetime as d
if not hasattr(d, 'UTC'): d.UTC = d.timezone.utc
import numpy as np, apf_outer, apf_roster as R
Path('/tmp/gs').mkdir(exist_ok=True)
arc = apf_outer.parse_archive(Path('/sessions/affectionate-busy-carson/mnt/test folder/0A'))
byid = {e.name_id: e.table_index for e in arc.entries}
heads = {i: byid[h] for i in range(10000) if (h := zlib.crc32(f'PLAYER_HEAD_ID_{i:04d}.IFF'.encode()) & 0xffffffff) in byid}
json.dump(heads, open('/tmp/gs/heads.json', 'w'))
data, _ = R.load_roster(Path('/sessions/affectionate-busy-carson/mnt/test folder/0A'))
tables, root = R.parse_root(data); P0 = tables[0].offset
u = open('/sessions/affectionate-busy-carson/mnt/uploads/current_xbox_roster.ROS', 'rb').read()[4:4 + len(data)]
def s16(o):
    e = o
    while u[e:e + 2] != b'\0\0': e += 2
    return u[o:e].decode('utf-16be', 'replace')
def ptr(f):
    v = struct.unpack_from('>i', u, f)[0]; return f + v - 1
names = []
for i in range(2254):
    o = P0 + i * 0x14C
    try: names.append([s16(ptr(o + 4)), s16(ptr(o))])
    except Exception: names.append(['?', '?'])
A = np.frombuffer(u, np.uint8, 2254 * 0x14C, P0).reshape(2254, 0x14C)
np.save('/tmp/gs/cur_players.npy', A); json.dump(names, open('/tmp/gs/cur_names.json', 'w'))
v8 = A[:, 8].astype(int) * 256 + A[:, 9]; va = A[:, 10].astype(int) * 256 + A[:, 11]
for last in sys.argv[1:]:
    for i, x in enumerate(names):
        if x[1] == last:
            h = va[i]
            print(i, x, 'name id', v8[i], 'head', h, 'shared with', [names[j] for j in np.nonzero(va == h)[0] if j != i])
