"""Export the current Landmark-install Cleveland model (exactly what inplace.py writes) to GLB + OBJ/MTL."""
import os, sys, json, struct, numpy as np
os.environ.setdefault('CLE_FIELD_X', '0'); os.environ.setdefault('CLE_INSIDE_ONLY', '1')
sys.path.insert(0, 'tools'); sys.path.insert(0, '.')
import render_cle, cle_ground
from inplace import split_seats, DONORS

COL = {  # display colours (what the in-game tints aim for, from the 1993 photos)
    'screen': (0.55, 0.58, 0.60), 'seat_yellow': (0.82, 0.66, 0.20), 'steps': (0.62, 0.62, 0.60), 'masonry': (0.80, 0.72, 0.55),
    'grass': (0.22, 0.42, 0.16), 'track': (0.55, 0.36, 0.22), 'seat_box': (0.70, 0.10, 0.08),
    'seat_main': (0.12, 0.26, 0.62), 'dark': (0.16, 0.19, 0.18), 'steel': (0.46, 0.53, 0.47), 'structure': (0.60, 0.60, 0.58),
    'padwall': (0.12, 0.22, 0.55), 'lights': (1.0, 0.97, 0.85), 'scoreboard': (0.05, 0.05, 0.05), 'lamps': (1.0, 0.98, 0.88), 'ads': (0.85, 0.15, 0.12)}

parts, extra, hull = render_cle.build()
parts['grass'], parts['track'] = cle_ground.build_ground(field_hull=hull)
parts['seat_box'], parts['seat_main'] = split_seats(parts)
groups = [(g[0], g[1]) for g in DONORS['wm']['groups']]
meshes = []
for name, keys in groups:
    Ps, Ts, base = [], [], 0
    for k in keys:
        P, N, UV, T = parts[k].arrays()
        if not len(T): continue
        Ps.append(P); Ts.append(T + base); base += len(P)
    if not Ps: continue
    P = np.vstack(Ps) / 100.0; T = np.vstack(Ts)       # cm -> m
    P[:, 2] *= -1; T = T[:, ::-1]                        # game is left-handed; mirror z for glTF/OBJ, keep winding
    meshes.append((name, P.astype(np.float32), T.astype(np.uint32)))

# ---- GLB
bin_, bviews, acc, prims, mats = bytearray(), [], [], [], []
for i, (name, P, T) in enumerate(meshes):
    def add(data, target):
        off = len(bin_); bin_.extend(data); bin_.extend(b'\0' * ((-len(bin_)) % 4))
        bviews.append({'buffer': 0, 'byteOffset': off, 'byteLength': len(data), 'target': target}); return len(bviews) - 1
    bp = add(P.tobytes(), 34962); bi = add(T.ravel().tobytes(), 34963)
    acc.append({'bufferView': bp, 'componentType': 5126, 'count': len(P), 'type': 'VEC3', 'min': P.min(0).tolist(), 'max': P.max(0).tolist()})
    acc.append({'bufferView': bi, 'componentType': 5125, 'count': T.size, 'type': 'SCALAR'})
    c = COL.get(name, (0.7, 0.7, 0.7))
    mats.append({'name': name, 'pbrMetallicRoughness': {'baseColorFactor': [*c, 1.0], 'metallicFactor': 0.0, 'roughnessFactor': 0.9}, 'doubleSided': True})
    prims.append({'attributes': {'POSITION': len(acc) - 2}, 'indices': len(acc) - 1, 'material': i})
gl = {'asset': {'version': '2.0', 'generator': 'cleveland export'}, 'scene': 0, 'scenes': [{'nodes': [0]}],
      'nodes': [{'mesh': 0, 'name': 'Cleveland_Municipal_Stadium_WM6'}], 'meshes': [{'name': 'stadium', 'primitives': prims}],
      'materials': mats, 'accessors': acc, 'bufferViews': bviews, 'buffers': [{'byteLength': len(bin_)}]}
js = json.dumps(gl).encode(); js += b' ' * ((-len(js)) % 4)
glb = struct.pack('<III', 0x46546C67, 2, 12 + 8 + len(js) + 8 + len(bin_)) + struct.pack('<II', len(js), 0x4E4F534A) + js + struct.pack('<II', len(bin_), 0x004E4942) + bytes(bin_)
os.makedirs('export', exist_ok=True)
open('export/Cleveland_WM10.glb', 'wb').write(glb)

# ---- OBJ + MTL
with open('export/Cleveland_WM10.mtl', 'w') as m:
    for name, _, _ in meshes:
        c = COL.get(name, (0.7, 0.7, 0.7)); m.write(f'newmtl {name}\nKd {c[0]:.3f} {c[1]:.3f} {c[2]:.3f}\nKa 0 0 0\nd 1\n\n')
with open('export/Cleveland_WM10.obj', 'w') as o:
    o.write('# Cleveland Municipal Stadium (WM10, as installed in Landmark Coliseum). Units: metres, y up, field centre at origin.\nmtllib Cleveland_WM10.mtl\n')
    base = 1
    for name, P, T in meshes:
        o.write(f'o {name}\nusemtl {name}\n')
        o.write(''.join(f'v {x:.3f} {y:.3f} {z:.3f}\n' for x, y, z in P))
        o.write(''.join(f'f {a + base} {b + base} {c + base}\n' for a, b, c in T))
        base += len(P)
for name, P, T in meshes: print(name.ljust(11), len(P), 'verts', len(T), 'tris')
print('total', sum(len(P) for _, P, _ in meshes), 'verts')
