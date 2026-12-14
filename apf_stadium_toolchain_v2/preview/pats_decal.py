"""pats_decal.py IN.png OUT.png X Y W : Nike swoosh as a flat decal stuck on the shoulder at (|X|, Y) on the front,
projected along the surface normal there (no foreshortening).  B = white home / navy road."""
import sys, os; sys.path.insert(0, os.path.dirname(os.path.abspath(__file__))); import _paths
import numpy as np
from PIL import Image, ImageDraw
src, dst = sys.argv[1], sys.argv[2]; TX, TY, SWW = map(float, sys.argv[3:6])
pos = np.load(os.path.expanduser('~/w/bake_jersey.npy')); ok = ~np.isnan(pos[..., 0])
im = np.asarray(Image.open(src).convert('RGB')).copy(); R, G, Bm = im[..., 0] > 128, im[..., 1] > 128, im[..., 2] > 128
STR = G | Bm
Wd, Hd = 400, 150
P0 = [(0.0, 0.40), (0.05, 0.62), (0.12, 0.82), (0.22, 0.95), (0.34, 0.97), (0.48, 0.88), (0.66, 0.66), (0.84, 0.36), (1.0, 0.0),
      (0.70, 0.40), (0.52, 0.62), (0.36, 0.73), (0.25, 0.72), (0.16, 0.64), (0.10, 0.52), (0.05, 0.40)]
img = Image.new('L', (Wd, Hd), 0); ImageDraw.Draw(img).polygon([(x * (Wd - 1), y * (Hd - 1)) for x, y in P0], fill=255)
SW = np.asarray(img) > 128; h, w = SW.shape; SWH = SWW * h / w
rr, cc = np.nonzero(ok); Pt = pos[ok]; tot = 0
for sg in (1, -1):
    tgt = np.array([TX * sg, TY, 20.0])
    cand = Pt[(np.abs(Pt[:, 0] - tgt[0]) < 0.8) & (np.abs(Pt[:, 1] - TY) < 0.8)]
    c = cand[np.argmax(cand[:, 2])]                                    # front-most surface point there
    near = Pt[np.linalg.norm(Pt - c, axis=1) < 3.0]
    q = near - near.mean(0); _, _, vt = np.linalg.svd(q, full_matrices=False); n = vt[2]
    if n @ np.array([sg * 0.3, 0.2, 1.0]) < 0: n = -n
    e1 = np.cross([0, 1.0, 0], n); e1 /= np.linalg.norm(e1)            # horizontal across the decal
    if e1[0] * sg < 0: e1 = -e1                                        # +u toward the outside of the shoulder
    e2 = np.cross(n, e1); e2 *= np.sign(e2[1])                         # +v up
    d = Pt - c; u = d @ e1 / SWW + 0.5; v = 0.5 - d @ e2 / SWH; dn = d @ n
    if sg == -1: u = 1 - u                                             # both read the same from the front
    m = (u >= 0) & (u < 1) & (v >= 0) & (v < 1) & (np.abs(dn) < 1.5)
    ix = np.clip((u[m] * w).astype(int), 0, w - 1); iy = np.clip((v[m] * h).astype(int), 0, h - 1)
    hit = np.zeros(len(Pt), bool); hit[np.nonzero(m)[0]] = SW[iy, ix]
    hit &= ~STR[rr, cc]
    Bm[rr[hit], cc[hit]] = True; R[rr[hit], cc[hit]] = False; tot += hit.sum()
    print('side', sg, 'centre', c.round(1), 'normal', n.round(2))
o = np.zeros_like(im); o[R, 0] = 255; o[G & ~R, 1] = 255; o[Bm & ~R & ~G, 2] = 255
Image.fromarray(o).save(dst); print('swoosh texels', tot)
