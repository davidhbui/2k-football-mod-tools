"""Patriots 2020-present shoulder art (shoulder 02), from the user's reference photos.  pats_art6.py OUT.png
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
    # ACC29: Nike swoosh on the front of the shoulder cap, just below the stripe block (B: white home / navy road)
    if P_.get('SW_W'):
        from PIL import ImageDraw
        Wd, Hd = 400, 150
        P0 = [(0.0, 0.40), (0.05, 0.62), (0.12, 0.82), (0.22, 0.95), (0.34, 0.97), (0.48, 0.88), (0.66, 0.66), (0.84, 0.36), (1.0, 0.0),
              (0.70, 0.40), (0.52, 0.62), (0.36, 0.73), (0.25, 0.72), (0.16, 0.64), (0.10, 0.52), (0.05, 0.40)]
        im_ = Image.new('L', (Wd, Hd), 0); ImageDraw.Draw(im_).polygon([(x * (Wd - 1), y * (Hd - 1)) for x, y in P0], fill=255)
        SWm = np.asarray(im_) > 128; sh_, sw_ = SWm.shape
        SW_W = P_['SW_W']; SW_H = SW_W * sh_ / sw_ * 1.0
        # around the arm s>0 = front; along the arm: tip toward the hand.  Seen from the front, the hook is on the
        # shoulder (inner) side and the tail rises toward the outside of the arm, mirrored per arm so both read the same
        us = (s - P_['SW_S']) / SW_W + 0.5; vs = (t - P_['SW_T']) / SW_H + 0.5
        inb2 = (us >= 0) & (us < 1) & (vs >= 0) & (vs < 1)
        uu = us if sg * P_.get('SW_FLIP', 1) > 0 else 1 - us
        ix2 = np.clip((uu * sw_).astype(int), 0, sw_ - 1)            # image x runs around the arm
        iy2 = np.clip((vs * sh_).astype(int), 0, sh_ - 1)            # image y runs down the arm
        hit2 = inb2 & SWm[iy2, ix2] & ~STRIPES[rows, cols]
        Bm[rows[hit2], cols[hit2]] = True; G[rows[hit2], cols[hit2]] = False; R[rows[hit2], cols[hit2]] = False
        print('   swoosh texels', int(hit2.sum()))
o = np.zeros((H, W, 3), np.uint8); o[R, 0] = 255; o[G & ~R, 1] = 255; o[Bm & ~R & ~G, 2] = 255
Image.fromarray(o).save(sys.argv[1]); print('ok', R.sum(), G.sum(), Bm.sum())
