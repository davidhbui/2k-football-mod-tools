"""UV seams of a draw: boundary edges whose 3D edge also appears elsewhere with different UVs. Draws each seam on the
texture with matching coloured ticks (same colour = same place on the body), so graphics can be lined up across seams.
  seams.py DRAW TEX OUT [--size N] [--urep R]"""
import sys, os, argparse; sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import numpy as np, colorsys
from PIL import Image, ImageDraw
import uv_guide as G
from collections import defaultdict
def seam_pairs(P, U, W, tris, ur=1):
    key = lambda i: tuple(np.round(P[i], 2))
    edges = defaultdict(list)
    for t in tris:
        for a, b in ((t[0], t[1]), (t[1], t[2]), (t[2], t[0])):
            edges[frozenset((key(a), key(b)))].append((a, b))
    seams = []
    for k, lst in edges.items():
        if len(lst) == 2:
            (a1, b1), (a2, b2) = lst
            if key(a1) != key(a2): a2, b2 = b2, a2
            uvd = abs(U[a1] - U[a2]) + abs(W[a1] - W[a2]) + abs(U[b1] - U[b2]) + abs(W[b1] - W[b2])
            if uvd > 1e-3: seams.append(((a1, b1), (a2, b2)))
    return seams
if __name__ == '__main__':
    ap = argparse.ArgumentParser(); ap.add_argument('draw', type=int); ap.add_argument('tex'); ap.add_argument('out'); ap.add_argument('--size', type=int, default=1024)
    a = ap.parse_args(); P, dr, idx, U, W = G.mesh(); S = a.size; T = G.tris(dr, idx, a.draw)
    im = Image.open(a.tex).convert('RGB').resize((S, S)); d = ImageDraw.Draw(im)
    sm = seam_pairs(P, U, W, T)
    key = lambda i: tuple(np.round(P[i], 2))
    # chains: connected seam edges (by 3D position)
    par = {}
    def f(x):
        while par.setdefault(x, x) != x: x = par[x]
        return x
    for (a1, b1), _ in sm: par[f(key(a1))] = f(key(b1))
    comps = {}
    for e in sm: comps.setdefault(f(key(e[0][0])), []).append(e)
    pal = [(255,0,0),(0,255,0),(0,128,255),(255,255,0),(255,0,255),(0,255,255),(255,128,0),(160,80,255),(255,255,255),(128,255,128),(255,128,192),(128,128,255)]
    print('seam chains', len(comps))
    for ci, (k, es) in enumerate(sorted(comps.items(), key=lambda kv: -len(kv[1]))):
        c = pal[ci % len(pal)]; pts = []
        for (a1, b1), (a2, b2) in es:
            for x, y in ((a1, b1), (a2, b2)): d.line([(U[x] * S, W[x] * S), (U[y] * S, W[y] * S)], fill=c, width=4)
            pts.append((a1, a2))
        # numbered ticks along the chain: sort by 3D y then x; label every 3rd vertex on both sides
        pts.sort(key=lambda t: (P[t[0]][1], P[t[0]][0]))
        for j, (x1, x2) in enumerate(pts[::max(1, len(pts) // 5)]):
            for x in (x1, x2):
                d.ellipse([U[x] * S - 6, W[x] * S - 6, U[x] * S + 6, W[x] * S + 6], fill=c); d.text((U[x] * S + 8, W[x] * S - 6), f'{ci}.{j}', fill=c)
    im.save(a.out); print('ok', a.out)
