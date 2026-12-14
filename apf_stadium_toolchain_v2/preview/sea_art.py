"""Seahawks mask art: realigned shoulder/pants, new helmet stripe, new numbers.  sea_art.py OUTDIR"""
import sys, os; sys.path.insert(0, os.path.dirname(os.path.abspath(__file__))); import _paths
import numpy as np
from PIL import Image, ImageDraw, ImageFont, ImageFilter
from scipy import ndimage as ndi
OUT = sys.argv[1]; os.makedirs(OUT, exist_ok=True)
C = _paths.CACHE
def load(tag, nm): return np.asarray(Image.open(f'{C}/{tag}/{nm}.png').convert('RGB')).copy()
def bits(a): return a[..., 0] > 128, a[..., 1] > 128, a[..., 2] > 128
def rgb(R, G, B):
    o = np.zeros(R.shape + (3,), np.uint8); o[R, 0] = 255; o[G & ~R, 1] = 255; o[B & ~R & ~G, 2] = 255; return o

# ---------------- shoulder_11 (jersey graphics) ----------------
sh = load('stock', 'uniform_shoulder_11__shoulder_color'); R, G, B = bits(sh); H, W = R.shape
nR, nG = np.zeros_like(R), np.zeros_like(G)
# 1) sleeve/shoulder islands (rows 90..520): left island is the master, right island = its mirror (u -> 1024-u)
rows = slice(90, 521)
R = R.copy()
for yy in range(360, 521):                                  # front leg of the arch: widen 105..139 -> 102..141 so it meets
    if R[yy, 105:140].any(): R[yy, 102:142] = True           # the chest yoke exactly where it crosses the armhole seam
for M, N in ((R, nR), (G, nG)):
    left = M[rows, :512].copy(); N[rows, :512] = left; N[rows, 512:] = left[:, ::-1]
# 2) chest yoke (rows 590..700): left half is the master, mirrored about the body centre line u=716.75
CX = 716.75; ys = slice(585, 700)
yoke = R[ys].copy(); cols = np.arange(W); leftmask = (cols + 0.5) < CX
master = yoke & leftmask[None, :]
mir = np.zeros_like(master)
for x in np.nonzero(master.any(0))[0]:
    xm = int(np.floor(2 * CX - x))
    if 0 <= xm < W: mir[:, xm] |= master[:, x]
newyoke = master | mir
# wordmark: the letters are holes inside the old right band; move them with the band and cut them out again
old_right = yoke & ~leftmask[None, :]
filled = ndi.binary_fill_holes(ndi.binary_closing(old_right, iterations=6)) & ~old_right
filled &= np.arange(W)[None, :] > 780
lab, n = ndi.label(filled); letters = np.zeros_like(filled)
for i in range(1, n + 1):
    comp = lab == i
    if comp.sum() < 400: letters |= comp                     # glyph-sized holes only (not the V gap)
ry, rx = np.nonzero(old_right); my, mx = np.nonzero(mir)
dy, dx = int(round(my.mean() - ry.mean())), int(round(mx.mean() - rx.mean()))
letters = np.roll(np.roll(letters, dy, 0), dx, 1)
newyoke &= ~letters
nR[ys] |= newyoke
# 3) collar feathers (rows 20..70): left strip starts exactly at the back-centre seam (u=160); right = mirror
cs = slice(20, 70); strip = G[cs, :512].copy(); xs = np.nonzero(strip.any(0))[0]
shift = 160 - xs.min(); strip = np.roll(strip, shift, 1); strip[:, :160] = False
nG[cs, :512] |= strip; nG[cs, 512:] |= strip[:, ::-1]
# everything else on the texture unchanged
keep = np.ones((H, W), bool); keep[rows] = False; keep[ys] = False; keep[cs] = False
nR |= R & keep; nG |= G & keep
shoulder = rgb(nR, nG, B & keep)
Image.fromarray(shoulder).save(f'{OUT}/shoulder_11.png')

# ---------------- pants_21: stripe centred on the outer seam (u=0.5 of the texture) ----------------
pa = load('stock', 'uniform_pants_21__pants_color'); R, G, B = bits(pa)
band = slice(230, 300); colsR = np.nonzero((R | G)[:, band].sum(0) > 300)[0] + 230
c0 = (colsR.min() + colsR.max() + 1) / 2; d = int(round(256 - c0))
nR, nG = R.copy(), G.copy()
for M, N in ((R, nR), (G, nG)):
    seg = M[:, band].copy(); N[:, band] = False; N[:, 230 + d:300 + d] |= seg
Image.fromarray(rgb(nR, nG, B)).save(f'{OUT}/pants_21.png'); print('pants stripe centre', c0, '-> shift', d)

# ---------------- helmet_13: centre feather stripe ----------------
hw, hh = 256, 1024; u = np.arange(hw)[None, :] + 0.5 - 128; v = np.arange(hh)[:, None] + 0.5
on = (v > 70) & (v < 705)
edge = on & (np.abs(u) >= 19) & (np.abs(u) < 23)                      # thin action-green borders (G)
fe = np.zeros((hh, hw), bool)                                          # 12 wolf-grey feathers pointing to the back (R)
v0s = np.linspace(95, 655, 12)
for v0 in v0s:
    t = v - v0 - np.abs(u) * 0.9
    fe |= (t >= 0) & (t < 22) & (np.abs(u) < 16.5)
fe &= on
helmet = rgb(fe, edge, np.zeros_like(fe)); Image.fromarray(helmet).save(f'{OUT}/helmet_13.png')

# ---------------- numbers (new set in slot 11): Seahawks font, solid fill (B) + outline (G) ----------------
font_path = os.path.expanduser(next(p for p in ('~/Downloads/NFL_Seattle_Seahawks_Flat[1].ttf', '~/mnt/Downloads/NFL_Seattle_Seahawks_Flat[1].ttf') if os.path.exists(os.path.expanduser(p))))
OUTLINE = 9
for dgt in range(10):
    old = load('stock', f'uniform_number_10__number_{dgt}_color'); occ = old.sum(-1) > 60
    ys_, xs_ = np.nonzero(occ); bx0, bx1, by0, by1 = xs_.min(), xs_.max() + 1, ys_.min(), ys_.max() + 1
    bw, bh = bx1 - bx0 - 2 * OUTLINE, by1 - by0 - 2 * OUTLINE
    big = Image.new('L', (1400, 1400), 0); f = ImageFont.truetype(font_path, 900); dr = ImageDraw.Draw(big); dr.text((200, 100), str(dgt), font=f, fill=255)
    bb = big.getbbox(); g = big.crop(bb).resize((bw, bh), Image.LANCZOS)
    fill = np.zeros((512, 512), float); fill[by0 + OUTLINE:by0 + OUTLINE + bh, bx0 + OUTLINE:bx0 + OUTLINE + bw] = np.asarray(g) / 255
    F = fill > 0.5
    O = ndi.binary_dilation(F, iterations=OUTLINE) & ~F
    img = rgb(np.zeros_like(F), O, F); Image.fromarray(img).save(f'{OUT}/number_{dgt}_color.png')
    # normal map: bevel from the blurred number silhouette + fine diagonal twill inside the fill
    hgt = ndi.gaussian_filter((F | O).astype(float), 3.0); gy, gx = np.gradient(hgt)
    yy, xx = np.mgrid[0:512, 0:512]; tw = np.sin((xx + yy) * 2 * np.pi / 5.0) * 0.06 * F
    nx = np.clip(-gx * 6 + tw, -1, 1); ny = np.clip(-gy * 6 + tw, -1, 1)
    nm = np.zeros((512, 512, 4), np.uint8); nm[..., 0] = np.round(127.5 + nx * 127); nm[..., 1] = np.round(127.5 + ny * 127); nm[..., 3] = 255
    Image.fromarray(nm, 'RGBA').save(f'{OUT}/number_{dgt}_normal.png')
print('ok', OUT)
