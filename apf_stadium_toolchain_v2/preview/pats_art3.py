"""Patriots 2020-present shoulder art (shoulder 02), from the user's reference photos.  pats_art3.py OUT.png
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
# ---- stripe block (cm from the body centre line along the shoulder) ----
X0, X1, X2, X3 = 12.8, 16.0, 18.4, 21.6           # moved ~3 cm out toward the shoulder edge (reference: Stevenson #38)
YCUT = 46.0                                                   # bottom edge of the block on the chest and back
blk = ok & (np.nan_to_num(Y) >= YCUT)
G |= blk & (((ax >= X0) & (ax < X1)) | ((ax >= X2) & (ax < X3)))
Bm |= blk & (ax >= X1) & (ax < X2)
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
LOGO_W, T_C = 12.5, 7.0                                       # logo width (cm, around the arm) and centre along the arm
LOGO_H = LOGO_W * LH / LW
for sg in (1, -1):
    A = arms[sg]; side = ok & ((X > 18.0) if sg == 1 else (X < -18.0))
    P = pos[side]; t, th, rho = A.coords(P)
    cen = np.array([A.point(tt, 0.0, 0.0)[1] for tt in t])
    d = P - cen; ang = np.arctan2(d[:, 2], d[:, 1])           # 0 = top of the (T-posed) arm, + = toward the front
    s = ang * np.linalg.norm(d[:, 1:], axis=1)                # arc length around the arm
    top = np.abs(ang) < np.radians(100)
    u = 0.5 + s / LOGO_W; v = 0.5 + (t - T_C) / LOGO_H        # face (image right) toward the front (+s); top -> shoulder
    inb = top & (u >= 0) & (u < 1) & (v >= 0) & (v < 1)
    iy = np.clip((v * LH).astype(int), 0, LH - 1); ix = np.clip((u * LW).astype(int), 0, LW - 1)
    rows, cols = np.nonzero(side)
    for M, src in ((R, navy), (G, red), (Bm, light | border)):
        hit = inb & src[iy, ix]; M[rows[hit], cols[hit]] = True
o = np.zeros((H, W, 3), np.uint8); o[R, 0] = 255; o[G & ~R, 1] = 255; o[Bm & ~R & ~G, 2] = 255
Image.fromarray(o).save(sys.argv[1]); print('ok', R.sum(), G.sum(), Bm.sum())
