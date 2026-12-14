import os, sys, json, base64, math, numpy as np
os.environ.setdefault('CLE_FIELD_X', '0'); os.environ.setdefault('CLE_INSIDE_ONLY', '1')
sys.path.insert(0, 'tools'); sys.path.insert(0, '.')
import render_cle, cle_ground as cg, cleveland_model as cm
from inplace import split_seats, DONORS
from export_model import COL

parts, extra, hull = render_cle.build()
parts['grass'], parts['track'] = cg.build_ground(field_hull=hull)
parts['seat_box'], parts['seat_main'] = split_seats(parts)
P0 = cm.PARAMS
hexc = lambda c: '#%02x%02x%02x' % tuple(int(round(v * 255)) for v in c)
out = {}
for g in DONORS['wm']['groups']:
    name, keys = g[0], g[1]
    Ps, Ts, UVs, base = [], [], [], 0
    for k in keys:
        P, N, UV, T = parts[k].arrays()
        if not len(T): continue
        Ps.append(P); Ts.append(T + base); UVs.append(UV); base += len(P)
    if not Ps: continue
    P = (np.vstack(Ps) / 100).astype(np.float32); T = np.vstack(Ts).astype(np.uint32)
    out[name] = {'p': base64.b64encode(P.tobytes()).decode(), 'i': base64.b64encode(T.tobytes()).decode(), 'c': hexc(COL[name]),
                 'v': int(len(P)), 'mat': [int(x) for x in (g[2] or [42])]}
    if name == 'ads':
        out[name]['uv'] = base64.b64encode(np.vstack(UVs).astype(np.float32).tobytes()).decode()
# the game's own field + surround (what the grass ring leaves open), as a fan
rect = [(-cg.FIELD_HX, -cg.FIELD_HZ), (cg.FIELD_HX, -cg.FIELD_HZ), (cg.FIELD_HX, cg.FIELD_HZ), (-cg.FIELD_HX, cg.FIELD_HZ)]
fo = [tuple(q) for q in np.load('field_outer_loop_0055.npy')]; fm = [(-x, z) for x, z in fo]
loop0 = cm.front_loop(P0, ext=True)
ring = []
for k in range(200):   # same inner edge as the grass ring (cle_ground WM8+)
    a = 2 * math.pi * k / 200
    r = cg.LAST['grass_in'](a)       # WM63: exactly where our ground starts (same rule as the game build)
    ring.append((r * math.cos(a) / 100, 0.0, r * math.sin(a) / 100))
P = np.array([(0, 0, 0)] + ring, np.float32); T = np.array([(0, k + 1, (k + 1) % 200 + 1) for k in range(200)], np.uint32)
if np.cross(P[T[0, 1]] - P[0], P[T[0, 2]] - P[0])[1] < 0: T = T[:, [0, 2, 1]]
out['gamefield'] = {'p': base64.b64encode(P.tobytes()).decode(), 'i': base64.b64encode(T.tobytes()).decode(), 'c': '#3d6b3a', 'v': 201, 'mat': []}

loop = cm.front_loop(P0)
allP = np.vstack([parts[k].arrays()[0] for k in ('concrete', 'roof', 'seat_red', 'seat_blue') if len(parts[k].arrays()[3])]) / 100
dims = [
    ['Inside footprint', f"{np.ptp(allP[:,0]):.0f} m × {np.ptp(allP[:,2]):.0f} m"],
    ['Lower deck', f"{P0['L_ROWS']} rows, top at {(P0['L_FRONT'] + P0['L_ROWS'] * P0['L_RISE']) / 100:.1f} m"],
    ['Upper deck', f"{P0['U_ROWS']} rows, front at {P0['U_FRONT_Y'] / 100:.1f} m, top at {allP[:,1].max() if False else (P0['U_FRONT_Y'] + P0['U_FASCIA'] + P0['U_ROWS'] * P0['U_RISE']) / 100:.1f} m"],
    ['Bleachers', f"{P0['B_ROWS']} rows, top at {(P0['B_FRONT'] + P0['B_ROWS'] * P0['B_RISE']) / 100:.1f} m"],
    ['Roof top', f"{allP[:,1].max():.1f} m"],
    ['Sideline to wall', f"{(cg.radius(loop, 0) - 2438) / 100:.1f} m / {(cg.radius(loop, math.pi) - 2438) / 100:.1f} m"],
    ['End line to wall', f"{(cg.radius(loop, -math.pi / 2) - 5486) / 100:.1f} m (grandstand) / {(cg.radius(loop, math.pi / 2) - 5486) / 100:.1f} m (bleachers)"],
    ['Dirt track', f"{cg.TRACK_W / 100:.1f} m wide"],
    ['Vertices in game', f"{sum(v['v'] for k, v in out.items() if k != 'gamefield'):,}"],
]
json.dump({'parts': out, 'dims': dims}, open('/tmp/claude-0/viewer_data.json', 'w'))
print({k: v['v'] for k, v in out.items()}, dims)
