"""Tweaks on top of the ACC9 baseline (your art + rounded green):  sea_tweak.py IN.png OUT.png K [ANCHOR_PAD]
 - stretch the sleeve motif (green, gap, grey arch) toward the hem by K, anchored at the green's shoulder-side edge
   (the sleeve UVs squash the arm lengthwise, so the green read short and wide on the model); wing strips below the anchor
   and everything outside the sleeve are untouched
 - the swoosh is re-stamped unstretched at the new green's centre"""
import sys, os; sys.path.insert(0, os.path.dirname(os.path.abspath(__file__))); import _paths
import numpy as np
from PIL import Image
from scipy import ndimage as ndi
src, dst, K = sys.argv[1], sys.argv[2], float(sys.argv[3]); PAD = int(sys.argv[4]) if len(sys.argv) > 4 else 0
TIPX = int(sys.argv[5]) if len(sys.argv) > 5 else 0; TPW = float(sys.argv[6]) if len(sys.argv) > 6 else 1.4; GAPMIN = float(sys.argv[7]) if len(sys.argv) > 7 else 0
VFILL = int(sys.argv[8]) if len(sys.argv) > 8 else 0; SPLIT = float(sys.argv[9]) if len(sys.argv) > 9 else 3; SWDY = int(sys.argv[10]) if len(sys.argv) > 10 else 0
img = np.asarray(Image.open(src).convert('RGB')).copy()
R, G = img[..., 0] > 128, img[..., 1] > 128
pos = np.load(os.path.expanduser('~/w/bake_jersey.npy')); ok = ~np.isnan(pos[..., 0])
for half in (slice(0, 512), slice(512, 1024)):
    g = np.zeros_like(G); g[85:505, half] = G[85:505, half]
    solid = ndi.binary_fill_holes(g); hole = solid & ~g
    ys, xs = np.nonzero(solid); A = ys.max() + PAD                 # anchor: shoulder-side edge of the green
    hy, hx = np.nonzero(hole); sw = hole[hy.min():hy.max() + 1, hx.min():hx.max() + 1]
    sub = slice(85, A + 1)
    Rs, Gs = R[sub, half].copy(), solid[sub, half].copy()
    rows = np.arange(85, A + 1)
    srcrow = np.round(A - (A - rows) / K).astype(int)              # inverse map: new row r takes old row A-(A-r)/K
    srcrow = np.clip(srcrow, 85, A)
    Rn = R[srcrow][:, half]; Gn = solid[srcrow][:, half]
    # only the motif columns/rows above the anchor that belong to the sleeve island; keep the rest
    R[sub, half] = Rn & ok[sub, half]; G[sub, half] = Gn & ok[sub, half]
    # teardrop taper: from the widest row the green narrows smoothly to the (stretched) tip instead of a thin spike;
    # grey closer than the original gap is trimmed back
    gs = G[85:505, half].copy(); yy_, xx_ = np.nonzero(gs); yy_ += 85; xx_ += half.start
    widths = {y: (xx_[yy_ == y].min(), xx_[yy_ == y].max()) for y in np.unique(yy_)}
    yw = max(widths, key=lambda y: widths[y][1] - widths[y][0]); xa, xb = widths[yw]; xc, a = (xa + xb) / 2, (xb - xa) / 2
    ytip = yy_.min() - TIPX
    R0 = R.copy(); r_ = R.copy(); r_[:, :half.start] = False; r_[:, half.stop:] = False; r_[:85] = False; r_[505:] = False
    gap = np.percentile(ndi.distance_transform_edt(~ndi.binary_fill_holes(G & (np.arange(1024)[:, None] >= 85) & (np.arange(1024)[:, None] < 505) & (np.arange(1024)[None, :] >= half.start) & (np.arange(1024)[None, :] < half.stop)))[r_], 1)
    Y_, X_ = np.mgrid[0:1024, 0:1024]
    f = np.clip((yw - Y_) / max(yw - ytip, 1), 0, 1)
    tap = (Y_ <= yw) & (Y_ >= ytip) & (np.abs(X_ - xc) <= a * (1 - f ** TPW)) & (X_ >= half.start) & (X_ < half.stop)
    G[85:yw + 1, half] = False; G |= tap & ok; G[yw + 1:505, half] |= gs[yw + 1 - 85:, :]
    dn = ndi.distance_transform_edt(~(tap | (G & (Y_ > yw) & (Y_ < 505) & (X_ >= half.start) & (X_ < half.stop))))
    trim = r_ & (dn < (GAPMIN if GAPMIN > 0 else gap)); R &= ~trim
    # close the wide navy V under the tip: grey fills between the wings (closing), keeping the gap round the green and a
    # thin navy line straight down from the tip to the hem side
    if VFILL:
        box = (Y_ >= 85) & (Y_ <= yw) & (X_ >= half.start) & (X_ < half.stop)
        rr_ = R & box
        cl = ndi.binary_closing(rr_, structure=np.ones((3, 3)), iterations=VFILL) & box & ok
        gfull = ndi.binary_fill_holes(G & box | tap)
        dgn = ndi.distance_transform_edt(~gfull)
        add = cl & ~rr_ & (dgn >= (GAPMIN if GAPMIN > 0 else gap)) & ~((Y_ < ytip) & (np.abs(X_ - xc) < SPLIT))
        R |= add; print(f'   V fill: +{add.sum()} grey texels')
    print(f'   taper: widest row {yw} half-width {a:.0f}, tip row {ytip}, gap {gap:.1f}px, grey trimmed {trim.sum()}')
    # swoosh, unstretched, at the new green centre
    cy, cx = [int(v) for v in ndi.center_of_mass(G[85:505, half])]; cy += 85 + SWDY; cx += half.start
    yy, xx = np.nonzero(sw); G[cy - sw.shape[0] // 2 + yy, cx - sw.shape[1] // 2 + xx] = False
    print(f'half {half.start}: anchor row {A}, green rows now {np.nonzero(G[85:505, half].any(1))[0][[0, -1]] + 85}, '
          f'grey top row {np.nonzero(R[85:505, half].any(1))[0][0] + 85}')
out = img.copy(); out[..., 0] = np.where(R, 255, 0); out[..., 1] = np.where(G & ~R, 255, 0)
Image.fromarray(out).save(dst); print('ok')
