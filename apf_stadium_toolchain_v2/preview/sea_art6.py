"""Seahawks shoulder 11 = YOUR original art; only the green sleeve shape changes, worked in UV (the sleeve UVs are a near
even unwrap, so the shape drawn there is the shape you see): the flat edge on the shoulder side becomes a rounded dome
starting at the green's widest row, EXTRA px taller. Grey closer to the new green than your original gap is trimmed so the
navy gap stays the same width. Everything else (wings, chest band, wordmark, collar, swoosh) is untouched.
   sea_art6.py OUT.png [EXTRA_PX]"""
import sys, os; sys.path.insert(0, os.path.dirname(os.path.abspath(__file__))); import _paths
import numpy as np
from PIL import Image
from scipy import ndimage as ndi
C = _paths.CACHE; EXTRA = int(sys.argv[2]) if len(sys.argv) > 2 else 28
img = np.asarray(Image.open(f'{C}/stock/uniform_shoulder_11__shoulder_color.png').convert('RGB')).copy()
R, G = img[..., 0] > 128, img[..., 1] > 128
for half in (slice(0, 512), slice(512, 1024)):
    g = np.zeros_like(G); g[85:505, half] = G[85:505, half]
    solid = ndi.binary_fill_holes(g); hole = solid & ~g            # swoosh hole
    lab, n = ndi.label(solid); k = np.argmax(ndi.sum(solid, lab, range(1, n + 1))) + 1; solid = lab == k
    ys, xs = np.nonzero(solid); y0, y1 = ys.min(), ys.max()
    widths = np.array([solid[y].sum() for y in range(y0, y1 + 1)])
    yw = y0 + int(np.argmax(widths))                                  # widest row
    # which end is the flat (shoulder-side) edge: the end with the larger width
    flat_down = widths[-3:].mean() > widths[:3].mean()
    xr = np.nonzero(solid[yw])[0]; xc, a = (xr.min() + xr.max()) / 2, (xr.max() - xr.min()) / 2
    yy, xx = np.mgrid[0:1024, 0:1024]
    if flat_down:
        b = (y1 - yw) + EXTRA; dome = (yy >= yw) & (((xx - xc) / a) ** 2 + ((yy - yw) / b) ** 2 <= 1); keep = solid & (yy < yw)
    else:
        b = (yw - y0) + EXTRA; dome = (yy <= yw) & (((xx - xc) / a) ** 2 + ((yw - yy) / b) ** 2 <= 1); keep = solid & (yy > yw)
    dome &= (yy >= 85) & (yy < 505) & (xx >= half.start) & (xx < half.stop)
    new = (keep | dome) & ~hole
    # original navy gap (px) between green and grey, then keep at least that around the new green
    r = R.copy(); r[:, :half.start] = False; r[:, half.stop:] = False; r[:85] = False; r[505:] = False
    dg = ndi.distance_transform_edt(~solid); gap = np.percentile(dg[r], 1)
    dn = ndi.distance_transform_edt(~(keep | dome)); trim = r & (dn < gap)
    print(f'half {half.start}: green rows {y0}-{y1} widest {yw} ({2*a:.0f}px) flat side {"down" if flat_down else "up"}, '
          f'dome b {b}px; gap {gap:.1f}px; grey trimmed {trim.sum()}')
    G[85:505, half] = False; G |= new; R &= ~trim
out = img.copy(); out[..., 0] = np.where(R, 255, 0); out[..., 1] = np.where(G & ~R, 255, 0)
Image.fromarray(out).save(sys.argv[1]); print('ok')
