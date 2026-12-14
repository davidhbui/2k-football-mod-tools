"""Seahawks shoulder 11 = YOUR original art, with only the green sleeve shape changed: the flat top is replaced by a rounded
dome over its widest line (taller, as in the photos). Grey wings, the navy gap, chest band, wordmark and collar are untouched;
grey closer than the original gap to the new dome is trimmed back to keep that gap.   sea_art5.py OUT.png [EXTRA_CM]"""
import sys, os, json; sys.path.insert(0, os.path.dirname(os.path.abspath(__file__))); import _paths
import numpy as np
from PIL import Image
from scipy import ndimage as ndi
import sleeves_sl1 as SL, apf_pkg_build as B
C = _paths.CACHE
EXTRA = float(sys.argv[2]) if len(sys.argv) > 2 else 1.8      # how much taller (cm) the green gets toward the shoulder top
pos = np.load(os.path.expanduser('~/w/bake_jersey.npy')); H, W = pos.shape[:2]; ok = ~np.isnan(pos[..., 0])
X = np.nan_to_num(pos[..., 0])
rows = np.arange(H)[:, None] + np.zeros((1, W), int)
island = ok & (rows >= 85) & (rows < 505)
img = np.asarray(Image.open(f'{C}/stock/uniform_shoulder_11__shoulder_color.png').convert('RGBA')).copy()
Ro, Go = img[..., 0] > 128, img[..., 1] > 128
e, rec, raw, blocks = B.read_source(_paths.IDX, 'global.iff')
g = lambda f, k: bytes(blocks[f.parts[k].block_index][f.parts[k].offset:f.parts[k].offset + f.parts[k].length])
arms = SL.arms_from_hi(g([f for f in rec.files if f.name == 'player' and f.type_name == 'SCNE'][0], 0))
RAD = 7.0
Gn, Rn = Go.copy(), Ro.copy()
for sg in (1, -1):
    A = arms[sg]; side = island & ((X > 0) if sg == 1 else (X < 0)); rr, cc = np.nonzero(side)
    P = pos[side]; c0 = A.point(0.0, 0.0, 0.0)[1]; ax0 = A.axis_at(0.0); ax0 /= np.linalg.norm(ax0)
    t = (P - c0) @ ax0; d = P - (c0 + np.outer(t, ax0)); sa = np.arctan2(d[:, 2], d[:, 1]) * RAD
    g_, r_ = Go[side], Ro[side]
    # widest line of the green (in the t direction) and the outline of the green holes (swoosh) to keep
    best = None
    for tt in np.arange(t[g_].min(), t[g_].max(), 0.1):
        m = g_ & (np.abs(t - tt) < 0.15)
        if m.sum() > 5:
            w = np.percentile(sa[m], 99) - np.percentile(sa[m], 1)
            if best is None or w > best[0]: best = (w, tt, np.percentile(sa[m], 1), np.percentile(sa[m], 99))
    w, tw, s0, s1 = best; ttop = np.percentile(t[g_], 1) - EXTRA
    sc, a, b = (s0 + s1) / 2, (s1 - s0) / 2, tw - ttop
    dome = (t < tw) & (((sa - sc) / a) ** 2 + ((tw - t) / b) ** 2 <= 1)
    # keep the swoosh: it is a hole inside the original green -> do not fill it
    holes = (ndi.binary_fill_holes(Go[85:505]) & ~Go[85:505]); hole = np.zeros_like(Go); hole[85:505] = holes
    newg = (g_ | dome) & ~hole[side]
    removed = g_ & ~newg
    # original gap green->grey, measured in cm on the surface; keep at least that much around the new dome
    P_g = P[g_]; P_r = P[r_]
    from scipy.spatial import cKDTree
    gap0 = np.percentile(cKDTree(P_g).query(P_r)[0], 2)
    dist_new = cKDTree(P[newg]).query(P)[0]
    trim = r_ & (dist_new < gap0)
    print(f'side {sg}: widest t {tw:.2f} width {w:.2f} (s {s0:.2f}..{s1:.2f}); new top t {ttop:.2f} (+{EXTRA}cm)  '
          f'green texels {g_.sum()} -> {newg.sum()}  orig gap {gap0:.2f} cm  grey trimmed {trim.sum()}')
    Gn[rr, cc] = newg; Rn[rr[trim], cc[trim]] = False
out = img.copy()
out[..., 1] = np.where(Gn & ~Rn, 255, 0); out[..., 0] = np.where(Rn, 255, 0)
Image.fromarray(out[..., :3]).save(sys.argv[1]); print('ok')
