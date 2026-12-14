"""Patriots 2020-present shoulder art (shoulder 02), from the user's reference photos.  pats_art5.py OUT.png
  - red / (white home | navy road) / red block on top of each shoulder, between the collar and the sleeve, running from
    ~10 cm down the chest over the shoulder to the same depth on the back, cut straight across
  - Flying Elvis on the outer sleeve (facing the front on both arms) with a white border
Regions: G = red stripes + logo flag stripes; B = middle stripe + logo border/face/star; R = logo head.
Kit: shoulder home R=2 navy, G=3 red, B=0 white;  road R=2 navy, G=3 red, B=2 navy."""
import sys, os; sys.path.insert(0, os.path.dirname(os.path.abspath(__file__))); import _paths
import numpy as np
from PIL import Image
from scipy import ndimage as ndi
import sleeves_sl1 as SL, apf_pkg_build as B
pos = np.load(os.path.expanduser('~/w/bake_jersey.npy')); H, W = pos.shape[:2]; ok = ~np.isnan(pos[..., 0])
X, Y, Z = pos[..., 0], pos[..., 1], pos[..., 2]; ax = np.abs(np.nan_to_num(X))
R = np.zeros((H, W), bool); G = np.zeros_like(R); Bm = np.zeros_like(R)
import json
P_ = dict(LOGO_W=12.5, GAP=0.8, TC=None)
if os.environ.get('PATS_P'): P_.update(json.loads(os.environ['PATS_P']))
# ---- stripe block = exactly YOUR original stripes (stock shoulder 02 art, placed by eye in game): its green (red
#      stripes) stays red (G), its red (middle stripe) becomes our middle stripe (B: white home / navy road) ----
_st = np.asarray(Image.open(os.path.join(_paths.CACHE, 'stock', 'uniform_shoulder_02__shoulder_color.png')).convert('RGB'))
G |= _st[..., 1] > 128; Bm |= (_st[..., 0] > 128) & ~(_st[..., 1] > 128)
STRIPES = G | Bm
# ---- Flying Elvis on the outer sleeve ----
e, rec, raw, blocks = B.read_source(_paths.IDX, 'global.iff')
g = lambda f, k: bytes(blocks[f.parts[k].block_index][f.parts[k].offset:f.parts[k].offset + f.parts[k].length])
arms = SL.arms_from_hi(g([f for f in rec.files if f.name == 'player' and f.type_name == 'SCNE'][0], 0))
logo = np.asarray(Image.open(os.path.expanduser('~/mnt/Downloads/PC Handheld/NFL Games/PS3/toppng.com-new-england-patriots-logo-vector-512x512.png')).convert('RGBA')).astype(int)
a = logo[..., 3] > 128; ys, xs = np.nonzero(a); pad = 14
logo = logo[ys.min() - pad:ys.max() + pad, xs.min() - pad:xs.max() + pad]; a = logo[..., 3] > 128
rgbL = logo[..., :3]
navy = a & (rgbL.sum(-1) < 200); red = a & (rgbL[..., 0] > 150) & (rgbL[..., 1] < 90); light = a & ~navy & ~red
border = ndi.binary_dilation(a, iterations=8) & ~a
LH, LW = a.shape
LOGO_W = P_['LOGO_W']
LOGO_H = LOGO_W * LH / LW
for sg in (1, -1):
    A = arms[sg]; side = ok & ((X > 18.0) if sg == 1 else (X < -18.0))
    P = pos[side]; t, th, rho = A.coords(P)
    cen = np.array([A.point(tt, 0.0, 0.0)[1] for tt in t])
    d = P - cen; ang = np.arctan2(d[:, 2], d[:, 1])           # 0 = top of the (T-posed) arm, + = toward the front
    s = ang * np.linalg.norm(d[:, 1:], axis=1)                # arc length around the arm
    top = np.abs(ang) < np.radians(100)
    # logo sits right below the stripe block: its top edge just past where the block ends on the outside of the sleeve
    line = (np.abs(ang) < np.radians(15)); xs_ = np.abs(P[:, 0])
    c0 = A.point(0.0, 0.0, 0.0)[1]; ax0 = A.axis_at(0.0); ax0 = ax0 / np.linalg.norm(ax0); tun = (P - c0) @ ax0
    rows_, cols_ = np.nonzero(side); inS = STRIPES[rows_, cols_]
    wide = np.abs(ang) < np.radians(P_.get('EDGE_ANG', 70)); t_edge = float(np.percentile(tun[wide & inS], 99.5)) + P_['GAP'] if (line & inS).any() else 2.0
    pass  # print('   x at t=0..8 on the top line:', [round(float(np.median(xs_[line & (np.abs(tun - k) < 0.3)])), 1) if (line & (np.abs(tun - k) < 0.3)).any() else None for k in range(-4, 9, 2)]); t_edge = float(tt[0]) if len(tt) else 2.0
    T_C = P_['TC'] if P_['TC'] is not None else t_edge + LOGO_H / 2
    print('side', sg, 'block ends at t', round(t_edge, 2), 'logo centre t', round(T_C, 2), 'height', round(LOGO_H, 2))
    u = 0.5 + s / LOGO_W; v = 0.5 + (t - T_C) / LOGO_H        # face (image right) toward the front (+s); top -> shoulder
    inb = top & (u >= 0) & (u < 1) & (v >= 0) & (v < 1)
    iy = np.clip((v * LH).astype(int), 0, LH - 1); ix = np.clip((u * LW).astype(int), 0, LW - 1)
    rows, cols = np.nonzero(side)
    for M, src in ((R, navy), (G, red), (Bm, light | border)):
        hit = inb & src[iy, ix] & ~STRIPES[rows, cols]; M[rows[hit], cols[hit]] = True
o = np.zeros((H, W, 3), np.uint8); o[R, 0] = 255; o[G & ~R, 1] = 255; o[Bm & ~R & ~G, 2] = 255
Image.fromarray(o).save(sys.argv[1]); print('ok', R.sum(), G.sum(), Bm.sum())
