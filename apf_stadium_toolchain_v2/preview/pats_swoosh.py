"""pats_swoosh.py IN.png OUT.png [CX CY W] : add the Nike swoosh (B = white home / navy road) on the front of each
shoulder cap, just below the stripe block, projected from the front (Z>ZMIN texels only)."""
import sys, os; sys.path.insert(0, os.path.dirname(os.path.abspath(__file__))); import _paths
import numpy as np
from PIL import Image
from scipy import ndimage as ndi
src, dst = sys.argv[1], sys.argv[2]
CX, CY, SWW = (float(v) for v in (sys.argv[3:6] if len(sys.argv) > 5 else (22.5, 48.3, 6.5)))
ZMIN = 1.5
pos = np.load(os.path.expanduser('~/w/bake_jersey.npy')); ok = ~np.isnan(pos[..., 0]); X, Y, Z = [np.nan_to_num(pos[..., i]) for i in range(3)]
im = np.asarray(Image.open(src).convert('RGB')).copy(); R, G, Bm = im[..., 0] > 128, im[..., 1] > 128, im[..., 2] > 128
# Nike swoosh drawn from its outline: a short hook at the left, the belly at the bottom, a long tail tapering up to the right
from PIL import ImageDraw
Wd, Hd = 400, 150
P0 = [(0.0, 0.40), (0.05, 0.62), (0.12, 0.82), (0.22, 0.95), (0.34, 0.97), (0.48, 0.88), (0.66, 0.66), (0.84, 0.36), (1.0, 0.0),
      (0.70, 0.40), (0.52, 0.62), (0.36, 0.73), (0.25, 0.72), (0.16, 0.64), (0.10, 0.52), (0.05, 0.40)]
poly = [(x * (Wd - 1), y * (Hd - 1)) for x, y in P0]
img = Image.new('L', (Wd, Hd), 0); ImageDraw.Draw(img).polygon(poly, fill=255)
SW = np.asarray(img) > 128; ys, xs = np.nonzero(SW); SW = SW[ys.min():ys.max() + 1, xs.min():xs.max() + 1]
Image.fromarray((SW * 255).astype(np.uint8)).save(os.path.expanduser('~/mnt/Downloads/2k8Textures/_work/acc29/swoosh_shape.png'))
h, w = SW.shape; SWH = SWW * h / w
tot = 0
for sg in (1, -1):
    u = (X * sg - CX) / SWW + 0.5; v = (CY - Y) / SWH + 0.5
    if sg == -1: u = 1 - u                       # mirror position, keep the swoosh reading the same from the front
    m = ok & (Z > ZMIN) & (X * sg > 0) & (u >= 0) & (u < 1) & (v >= 0) & (v < 1)
    iy = np.clip((v[m] * h).astype(int), 0, h - 1); ix = np.clip((u[m] * w).astype(int), 0, w - 1)
    if sg == -1: ix = w - 1 - ix
    rr, cc = np.nonzero(m); hit = SW[iy, ix]
    Bm[rr[hit], cc[hit]] = True; G[rr[hit], cc[hit]] = False; R[rr[hit], cc[hit]] = False; tot += hit.sum()
o = np.zeros_like(im); o[R, 0] = 255; o[G & ~R, 1] = 255; o[Bm & ~R & ~G, 2] = 255
Image.fromarray(o).save(dst); print('swoosh texels', tot, 'shape', SW.shape)
