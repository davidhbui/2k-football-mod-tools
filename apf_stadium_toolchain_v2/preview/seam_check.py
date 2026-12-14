"""where does a mask change colour across a UV seam?  seam_check.py DRAW TEX [--urep R]  -> list of mismatches"""
import sys, os, argparse; sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import numpy as np
from PIL import Image
import uv_guide as G, seams as SM
def region(px):
    r, g, b = px; return 'R' if r > 128 else 'G' if g > 128 else 'B' if b > 128 else '.'
if __name__ == '__main__':
    ap = argparse.ArgumentParser(); ap.add_argument('draw', type=int); ap.add_argument('tex'); ap.add_argument('--urep', type=float, default=1)
    a = ap.parse_args(); P, dr, idx, U, W = G.mesh(); T = G.tris(dr, idx, a.draw)
    im = np.asarray(Image.open(a.tex).convert('RGB')); H, Wd = im.shape[:2]
    def at(i, j, t):
        u = (U[i] * (1 - t) + U[j] * t) * a.urep % 1 if a.urep != 1 else U[i] * (1 - t) + U[j] * t
        v = W[i] * (1 - t) + W[j] * t
        return region(im[min(H - 1, max(0, int(v * H))), min(Wd - 1, max(0, int(u * Wd)))]), (int(u * Wd), int(v * H))
    out = []
    for (a1, b1), (a2, b2) in SM.seam_pairs(P, U, W, T):
        for t in np.linspace(0, 1, 9):
            r1, p1 = at(a1, b1, t); r2, p2 = at(a2, b2, t)
            if r1 != r2: out.append((r1, p1, r2, p2, tuple(np.round(P[a1] * (1 - t) + P[b1] * t, 1))))
    for o in out: print(o)
    print(len(out), 'mismatched samples')
