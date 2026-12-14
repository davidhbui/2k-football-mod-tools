"""UV guide for a player draw: rasterise its triangles in texture space, coloured by where they sit on the body,
with the body centre line (x=0), mirror lines and island edges; overlay a mask texture.
  uv_guide.py DRAW TEX_PNG OUT_PNG [--size 1024] [--urep 1]"""
import sys, os, argparse; sys.path.insert(0, os.path.dirname(os.path.abspath(__file__))); import _paths
import numpy as np, pkg_read as PR, shoulder_reshape as SR, apf_pkg_build as B, glob, json
from apf_scne_mesh_writer import expand_strip
from PIL import Image, ImageDraw
def mesh(pkgdir=None):
    e, rec, raw, blocks = B.read_source(_paths.IDX, 'global.iff')
    g = lambda f, k: bytes(blocks[f.parts[k].block_index][f.parts[k].offset:f.parts[k].offset + f.parts[k].length])
    d = g([f for f in rec.files if f.name == 'player' and f.type_name == 'SCNE'][0], 0)
    n, m, s0, C, S, P, dr, idx = SR._mesh(d); V = m['vertex_count']; st = np.frombuffer(d, np.uint8, V * 24, m['streams'][1]['start']).reshape(V, 24)
    U = np.frombuffer(st[:, 6:8].tobytes(), '>i2') / 16384.; W = np.frombuffer(st[:, 14:16].tobytes(), '>i2') / 16384.
    return P, dr, idx, U, W
def tris(dr, idx, k):
    r = dr[k]; return [t for t in expand_strip(list(idx[r[1]:r[1] + r[2]])) if len(set(t)) == 3]
if __name__ == '__main__':
    ap = argparse.ArgumentParser(); ap.add_argument('draws'); ap.add_argument('tex'); ap.add_argument('out'); ap.add_argument('--size', type=int, default=1024)
    ap.add_argument('--urep', type=float, default=1); a = ap.parse_args()
    P, dr, idx, U, W = mesh(); S = a.size
    im = Image.open(a.tex).convert('RGB').resize((S, S)); base = np.asarray(im).astype(float)
    lay = Image.new('RGBA', (S, S), (0, 0, 0, 0)); d = ImageDraw.Draw(lay)
    for k in map(int, a.draws.split(',')):
        for t in tris(dr, idx, k):
            p = P[list(t)].mean(0); uv = [((U[i] * a.urep) % 1 * S if a.urep != 1 else U[i] * S, W[i] * S) for i in t]
            if max(x for x, _ in uv) - min(x for x, _ in uv) > S / 2: continue
            front = p[2] > 0; side = abs(p[0]) > 22
            col = (60, 160, 255, 70) if (front and not side) else (255, 160, 60, 70) if not side else (180, 80, 255, 70)
            d.polygon(uv, fill=col, outline=(255, 255, 255, 60))
    # centre line + body landmarks: vertices with |x|<0.6 (front/back seam of symmetry)
    for k in map(int, a.draws.split(',')):
        for t in tris(dr, idx, k):
            for i, j in ((t[0], t[1]), (t[1], t[2]), (t[2], t[0])):
                if abs(P[i, 0]) < 0.6 and abs(P[j, 0]) < 0.6: d.line([(U[i] * S, W[i] * S), (U[j] * S, W[j] * S)], fill=(255, 255, 0, 255), width=2)
    out = Image.alpha_composite(Image.fromarray(base.astype(np.uint8)).convert('RGBA'), lay); out.save(a.out); print('ok', a.out)
