import sys, os; sys.path.insert(0, os.path.dirname(os.path.abspath(__file__))); import _paths
import numpy as np
from PIL import Image
from scipy import ndimage as ndi
import sleeves_sl1 as SL, apf_pkg_build as B
C = _paths.CACHE
pos = np.load(os.path.expanduser('~/w/bake_jersey.npy')); H, W = pos.shape[:2]; ok = ~np.isnan(pos[..., 0])
X = np.nan_to_num(pos[..., 0])
rows = np.arange(H)[:, None] + np.zeros((1, W), int)
island = ok & (rows >= 85) & (rows < 505)
orig = np.asarray(Image.open(f'{C}/stock/uniform_shoulder_11__shoulder_color.png').convert('RGB'))
Ro, Go = orig[..., 0] > 128, orig[..., 1] > 128
e, rec, raw, blocks = B.read_source(_paths.IDX, 'global.iff')
g = lambda f, k: bytes(blocks[f.parts[k].block_index][f.parts[k].offset:f.parts[k].offset + f.parts[k].length])
arms = SL.arms_from_hi(g([f for f in rec.files if f.name == 'player' and f.type_name == 'SCNE'][0], 0))
RAD = 7.0; st = 0.1
for sg in (1, -1):
    A = arms[sg]; side = island & ((X > 0) if sg == 1 else (X < 0))
    P = pos[side]; c0 = A.point(0.0, 0.0, 0.0)[1]; ax0 = A.axis_at(0.0); ax0 /= np.linalg.norm(ax0)
    t = (P - c0) @ ax0; d = P - (c0 + np.outer(t, ax0)); ang = np.arctan2(d[:, 2], d[:, 1]); sa = ang * RAD
    g_ = Go[side]; r_ = Ro[side]
    print('side', sg)
    print(' green t', np.percentile(t[g_], [0, 2, 50, 98, 100]).round(2), ' s', np.percentile(sa[g_], [0, 2, 50, 98, 100]).round(2))
    for tt in np.arange(np.floor(t[g_].min()), t[g_].max() + 1, 0.5):
        m = g_ & (np.abs(t - tt) < 0.25)
        rm = r_ & (np.abs(t - tt) < 0.25) & (np.abs(sa) < 14)
        print(f'  t {tt:5.1f} green s {sa[m].min() if m.any() else 0:6.2f}..{sa[m].max() if m.any() else 0:6.2f}   grey s ' + (f'{np.sort(sa[rm])[[0,-1]].round(2)}' if rm.any() else '-'))
    # grid gap: min distance from green to grey in (s,t)
    S_ = np.arange(-20, 20, st); T_ = np.arange(-12, 14, st)
    gi = np.zeros((len(T_), len(S_)), bool); ri = gi.copy()
    ii = ((t - T_[0]) / st).astype(int).clip(0, len(T_) - 1); jj = ((sa - S_[0]) / st).astype(int).clip(0, len(S_) - 1)
    gi[ii[g_], jj[g_]] = True; ri[ii[r_], jj[r_]] = True
    gi = ndi.binary_closing(gi, iterations=2); dist = ndi.distance_transform_edt(~gi) * st
    print(' gap green->grey (min, p5):', dist[ri].min().round(2), np.percentile(dist[ri], 5).round(2))
    np.save(os.path.expanduser(f'~/w/orig_grid_{sg}.npy'), np.stack([gi, ndi.binary_closing(ri, iterations=2)]))
