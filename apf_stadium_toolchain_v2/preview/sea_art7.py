"""Seahawks shoulder 11 = YOUR original art, green reshaped INSIDE its original rows (so it never grows toward the shoulder
number, and nothing is stretched down the sleeve): rounded dome on the shoulder side, smooth teardrop taper to your
original tip; grey kept at least your original gap away; grey closes under the tip to a thin navy line.
   sea_art7.py OUT.png [WIDEST_FRAC] [TAPER_POW] [VFILL] """
import sys, os; sys.path.insert(0, os.path.dirname(os.path.abspath(__file__))); import _paths
import numpy as np
from PIL import Image
from scipy import ndimage as ndi
C = _paths.CACHE
WF = float(sys.argv[2]) if len(sys.argv) > 2 else 0.45; TPW = float(sys.argv[3]) if len(sys.argv) > 3 else 1.4
VFILL = int(sys.argv[4]) if len(sys.argv) > 4 else 24; SPLIT = 3
img = np.asarray(Image.open(f'{C}/stock/uniform_shoulder_11__shoulder_color.png').convert('RGB')).copy()
R, G = img[..., 0] > 128, img[..., 1] > 128
pos = np.load(os.path.expanduser('~/w/bake_jersey.npy')); ok = ~np.isnan(pos[..., 0])
Y_, X_ = np.mgrid[0:1024, 0:1024]
for half in (slice(0, 512), slice(512, 1024)):
    inh = (Y_ >= 85) & (Y_ < 505) & (X_ >= half.start) & (X_ < half.stop)
    g = G & inh; solid = ndi.binary_fill_holes(g); hole = solid & ~g
    lab, n = ndi.label(solid); k = np.argmax(ndi.sum(solid, lab, range(1, n + 1))) + 1; solid = lab == k
    ys, xs = np.nonzero(solid); ytip, ybot = ys.min(), ys.max()
    xr = np.nonzero(solid.any(0))[0]; xc, a = (xr.min() + xr.max()) / 2, (xr.max() - xr.min()) / 2
    yw = int(round(ybot - WF * (ybot - ytip)))                      # widest row, WF of the height up from the flat edge
    up = np.clip((Y_ - yw) / max(ybot - yw, 1), 0, 1)             # 0 at widest row -> 1 at the shoulder-side edge
    dome = (Y_ >= yw) & (Y_ <= ybot) & (np.abs(X_ - xc) <= a * np.sqrt(np.clip(1 - up ** 2, 0, 1)))
    f = np.clip((yw - Y_) / max(yw - ytip, 1), 0, 1)
    tap = (Y_ < yw) & (Y_ >= ytip) & (np.abs(X_ - xc) <= a * (1 - f ** TPW))
    new = (dome | tap) & inh & ok
    r = R & inh
    gap = np.percentile(ndi.distance_transform_edt(~solid)[r], 1)
    dn = ndi.distance_transform_edt(~new)
    trim = r & (dn < gap); R &= ~trim; r = R & inh
    # close the navy V under the tip, keep the gap and a thin navy line from the tip toward the hem
    box = inh & (Y_ <= yw)
    cl = ndi.binary_closing(r & box, structure=np.ones((3, 3)), iterations=VFILL) & box & ok
    add = cl & ~r & (dn >= gap) & ~((Y_ < ytip) & (np.abs(X_ - xc) < SPLIT))
    R |= add
    G &= ~inh; G |= new & ~hole
    print(f'half {half.start}: green rows {ytip}-{ybot} (unchanged), widest row {yw}, half-width {a:.0f}px, gap {gap:.1f}px, '
          f'grey trimmed {trim.sum()}, V fill +{add.sum()}')
out = img.copy(); out[..., 0] = np.where(R, 255, 0); out[..., 1] = np.where(G & ~R, 255, 0)
Image.fromarray(out).save(sys.argv[1]); print('ok')
