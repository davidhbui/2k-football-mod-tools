"""Accurate Seahawks (2012-present Nike) + Patriots (2020-present) mask art.  uni_art2.py OUTDIR
Seahawks: collar 12 feathers/side, pants 12 action-green feathers on the side seam (no band), helmet tonal feather
stripe on the crown tapering to a point at the back, numbers from sea_new (Seahawks font).
Patriots: red/white/red (home) - red/navy/red (road) rings around each arm by the shoulder; own pants file (23): navy
with thick red / thin white / thick red."""
import sys, os, shutil; sys.path.insert(0, os.path.dirname(os.path.abspath(__file__))); import _paths
import numpy as np
from PIL import Image
from scipy import ndimage as ndi
OUT = sys.argv[1]; os.makedirs(OUT, exist_ok=True); C = _paths.CACHE
SEA = os.path.expanduser('~/mnt/Downloads/2k8Textures/_work/sea_new')
def rgb(R, G, B=None):
    B = np.zeros_like(R) if B is None else B
    o = np.zeros(R.shape + (3,), np.uint8); o[R, 0] = 255; o[G & ~R, 1] = 255; o[B & ~R & ~G, 2] = 255; return o
def bits(a): return a[..., 0] > 128, a[..., 1] > 128, a[..., 2] > 128

def feather(h, w, ang=0.0):
    """stylised feather (vane with a notch), pointing up, h x w px boolean"""
    y, x = np.mgrid[0:h, 0:w] + 0.5; yy = y / h; xx = (x - w / 2) / (w / 2)
    half = np.sin(np.pi * np.clip(yy, 0, 1)) ** 0.7 * (1 - 0.35 * yy)          # leaf outline, wider near the top
    body = np.abs(xx) < half
    notch = (np.abs(xx - 0.25) < 0.10) & (yy > 0.35) & (yy < 0.60)             # one cut in the vane
    shaft = (np.abs(xx) < 0.10) & (yy > 0.85)
    return (body & ~notch) | shaft

# ---------------- Seahawks shoulder 11: 12 collar feathers per side ----------------
sh = np.asarray(Image.open(f'{SEA}/shoulder_11.png').convert('RGB')).copy(); R, G, B = bits(sh)
orig = np.asarray(Image.open(f'{C}/stock/uniform_shoulder_11__shoulder_color.png').convert('RGB'))[20:70, :512, 1] > 128
band = ndi.binary_fill_holes(ndi.binary_closing(orig, iterations=3)); holes = band & ~orig
lab, n = ndi.label(holes); sizes = ndi.sum(holes, lab, range(1, n + 1)); k = int(np.argsort(sizes)[len(sizes) // 2]) + 1
ys, xs = np.nonzero(lab == k); chev = (lab == k)[ys.min():ys.max() + 1, xs.min():xs.max() + 1]
by = np.nonzero(band.any(1))[0]; G[20:70, :] = False
x0, x1 = 160, 403; strip = np.zeros((50, 512), bool); strip[by.min():by.max() + 1, x0:x1] = True
for i in range(12):
    cx = int(x0 + (i + 0.5) * (x1 - x0) / 12); cy = (by.min() + by.max()) // 2
    hy, hx = np.nonzero(chev); strip[cy - chev.shape[0] // 2 + hy, cx - chev.shape[1] // 2 + hx] = False
G[20:70, :512] = strip
G[20:70, 512:] = G[20:70, :512][:, ::-1]
Image.fromarray(rgb(R, G, B)).save(f'{OUT}/sea_shoulder_11.png')

# ---------------- Seahawks pants 21: 12 green feathers down the outer seam ----------------
pw = 512; R = np.zeros((pw, pw), bool); G = np.zeros_like(R)
po = np.asarray(Image.open(f'{C}/stock/uniform_pants_21__pants_color.png').convert('RGB'))[..., 1] > 128
lab, n = ndi.label(po); sizes = ndi.sum(po, lab, range(1, n + 1)); k = int(np.argsort(sizes)[len(sizes) // 2]) + 1
ys, xs = np.nonzero(lab == k); fe = (lab == k)[ys.min():ys.max() + 1, xs.min():xs.max() + 1]
v0, v1 = 0.15 * pw, 0.98 * pw; step = (v1 - v0) / 12
scale = min(step * 0.85 / fe.shape[0], 30 / fe.shape[1])
fe = np.asarray(Image.fromarray(fe.astype(np.uint8) * 255).resize((max(1, int(fe.shape[1] * scale)), max(1, int(fe.shape[0] * scale))), Image.LANCZOS)) > 127
for i in range(12):
    cy = int(v0 + (i + 0.5) * step); hy, hx = np.nonzero(fe); R[cy - fe.shape[0] // 2 + hy, 256 - fe.shape[1] // 2 + hx] = True
Image.fromarray(rgb(R, G)).save(f'{OUT}/sea_pants_21.png')

# ---------------- Seahawks helmet 13: tonal feather on the crown, tapering to a point at the back ----------------
hw, hh = 256, 1024; u = np.arange(hw)[None, :] + 0.5 - 128; v = np.arange(hh)[:, None] + 0.5
vb, vf = 95.0, 690.0                                                          # back point .. front of the crown stripe
s = np.clip((v - vb) / (vf - vb), 0, 1)                                       # 0 at the back point, 1 at the front
halfw = 15 * np.sqrt(s)                                                       # tapers to a point at the back
inside = (v >= vb) & (v <= vf) & (np.abs(u) < halfw)
shaft = inside & (np.abs(u) < 1.6)
barb = inside & (np.mod(v - vb - np.abs(u) * 1.25, 14) < 6)                   # barbs sweeping toward the back
R = shaft | barb
Image.fromarray(rgb(R, np.zeros_like(R))).save(f'{OUT}/sea_helmet_13.png')

# numbers: same Seahawks-font set as SH1
for f in os.listdir(SEA):
    if f.startswith('number_'): shutil.copy2(f'{SEA}/{f}', f'{OUT}/sea_{f}')

# ---------------- Patriots shoulder 02: rings around each arm by the shoulder ----------------
import sleeves_sl1 as SL, apf_pkg_build as B
e, rec, raw, blocks = B.read_source(_paths.IDX, 'global.iff')
g = lambda f, k: bytes(blocks[f.parts[k].block_index][f.parts[k].offset:f.parts[k].offset + f.parts[k].length])
arms = SL.arms_from_hi(g([f for f in rec.files if f.name == 'player' and f.type_name == 'SCNE'][0], 0))
pos = np.load(os.path.expanduser('~/w/bake_jersey.npy')); H, W = pos.shape[:2]
T = np.full((H, W), np.nan); ok = ~np.isnan(pos[..., 0])
for sg in (1, -1):
    side = ok & ((pos[..., 0] > 17.5) if sg == 1 else (pos[..., 0] < -17.5))
    t, th, rho = arms[sg].coords(pos[side]); T[side] = t
BANDS = (1.0, 2.2, 3.4, 4.6)                                                  # red | white (home) / navy (road) | red, cm along the arm
G = (T >= BANDS[0]) & (T < BANDS[1]) | (T >= BANDS[2]) & (T < BANDS[3])       # G = red (shoulder record byte 3 = 03)
R = (T >= BANDS[1]) & (T < BANDS[2])                                          # R = white home / navy road (byte 2)
G[np.isnan(T)] = False; R[np.isnan(T)] = False
Image.fromarray(rgb(R, G)).save(f'{OUT}/pats_shoulder_02.png')

# ---------------- Patriots pants 23: navy, thick red / thin white / thick red on the outer seam ----------------
R = np.zeros((512, 512), bool); G = np.zeros_like(R)
R[:, 236:254] = True; G[:, 254:258] = False; G[:, 254:258] = True; R[:, 258:276] = True   # centred on u = 256
Image.fromarray(rgb(R, G)).save(f'{OUT}/pats_pants_23.png')
print('ok', OUT)
