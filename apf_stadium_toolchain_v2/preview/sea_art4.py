"""Seahawks home/road shoulder graphic (shoulder 11) from reference photos (Nike Vapor F.U.S.E, 2025-26):
 - wolf-grey band (R) nearly horizontal across the upper chest, starting part-way in from the collar with an angled
   inner end, through the armhole and on around the sleeve as a ring (arm-down: one level band), short angled pieces on
   the back at each side
 - action-green shoulder cap (G) on top of the shoulder above the band, with a navy swoosh
 - green collar trim with 12 navy feathers each side (G), back seam to the V
 - SEAHAWKS wordmark (from your art) on the player's left chest band
Built from per-texel 3D positions (bake.py) so pieces meet across the UV seams.   sea_art4.py OUT.png"""
import sys, os; sys.path.insert(0, os.path.dirname(os.path.abspath(__file__))); import _paths
import numpy as np
from PIL import Image
from scipy import ndimage as ndi
import sleeves_sl1 as SL, apf_pkg_build as B
C = _paths.CACHE
import json
P_ = dict(TG0=-4.0, TIP=5.4, TOPF=0.38, W0=6.0, D1=0.4, D2=2.1, TBOT=8.8, PW=1.8, FL=1.6, FW=0.8, SPLIT=0.3, UP=0.3, RAD=7.0)
if os.environ.get('SEA_P'): P_.update(json.loads(os.environ['SEA_P']))
RAD = P_['RAD']
pos = np.load(os.path.expanduser('~/w/bake_jersey.npy')); H, W = pos.shape[:2]; ok = ~np.isnan(pos[..., 0])
X, Y, Z = [np.nan_to_num(pos[..., i]) for i in range(3)]; ax = np.abs(X)
rows = np.arange(H)[:, None] + np.zeros((1, W), int)
panel = ok & (rows >= 505); island = ok & (rows >= 85) & (rows < 505)
R = np.zeros((H, W), bool); G = np.zeros_like(R)
# ---- chest/back band on the torso panels ----
XIN_F, XIN_B, X_ARM = 5.5, 14.0, 18.6
Y0, HB, SLOPE, CUT = 45.6, 5.0, 0.0, 0.9            # level band (straight across)          # band bottom at the inner end, height, rise per cm outward, inner-end slant
def band(xin):
    ylo = Y0 + SLOPE * (ax - xin)
    inner = ax >= xin + (Y - ylo) * CUT               # angled inner end (longer at the bottom edge)
    return (Y >= ylo) & (Y < ylo + HB) & inner
R |= panel & (Z > 0) & band(XIN_F)
R |= panel & (Z < 0) & band(XIN_B)
# ---- sleeve: ring at the arm position where the torso band reaches the armhole; cap above it ----
e, rec, raw, blocks = B.read_source(_paths.IDX, 'global.iff')
g = lambda f, k: bytes(blocks[f.parts[k].block_index][f.parts[k].offset:f.parts[k].offset + f.parts[k].length])
arms = SL.arms_from_hi(g([f for f in rec.files if f.name == 'player' and f.type_name == 'SCNE'][0], 0))
logo_sw = None
for sg in (1, -1):
    A = arms[sg]; side = island & ((X > 0) if sg == 1 else (X < 0))
    P = pos[side]; t, th, rho = A.coords(P)
    c0 = A.point(0.0, 0.0, 0.0)[1]; ax0 = A.axis_at(0.0); ax0 = ax0 / np.linalg.norm(ax0)
    tl = lambda Q: (Q - c0) @ ax0                     # distance along the arm from its root, NOT clamped at 0
    t = tl(P)
    cen = c0 + np.outer(t, ax0); d = P - cen
    ang = np.arctan2(d[:, 2], d[:, 1])                # 0 = top of the T-posed arm (= outside of a hanging arm)
    # t where the front band meets the armhole: seam points of the band
    seam = panel & (Z > 0) & band(XIN_F) & (ax > X_ARM - 0.6) & ((X > 0) if sg == 1 else (X < 0))
    ts = tl(pos[seam]); t_lo, t_hi = np.percentile(ts, 3), np.percentile(ts, 97)
    s_arc = ang * np.linalg.norm(d[:, 1:], axis=1)
    # ---- 2025 sleeve graphic from the JSN photo: green drop (wide flat top, pointed tip toward the hem) on the outside of
    #      the sleeve, thin navy outline, wolf-grey wings cupping it front and back down to a flat bottom above the hem,
    #      split at the bottom centre by a navy line; shoulder top above the drop stays navy ----
    sa = ang * RAD                                    # arc length around the arm at a fixed radius (cm), + = front
    TG0, TIP, W0, D1, D2, TBOT, SPLIT = P_['TG0'], P_['TIP'], P_['W0'], P_['D1'], P_['D2'], P_['TBOT'], P_['SPLIT']
    st = 0.05; S_ = np.arange(-26, 26, st); T_ = np.arange(-12, 14, st); SS, TT = np.meshgrid(S_, T_)
    TM = TG0 + P_['TOPF'] * (TIP - TG0)               # widest line: rounded (elliptical) dome above it, tapering to a point below
    up_ = np.clip((TM - TT) / (TM - TG0), 0, 1); dn = np.clip((TT - TM) / (TIP - TM), 0, 1)
    wd = np.where(TT < TM, W0 * np.sqrt(np.clip(1 - up_ ** 2, 0, 1)), W0 * (1 - dn ** P_['PW']))
    drop = (TT >= TG0) & (TT <= TIP) & (np.abs(SS) <= wd)
    dist = ndi.distance_transform_edt(~drop) * st
    grey = (dist > D1) & (dist <= D2) & (TT < TBOT) & (TT >= TG0 - P_['UP'])
    grey |= (TT > TIP - P_['FL']) & (TT < TBOT) & (np.abs(SS) < W0 * P_['FW'])   # wings flare out under the tip to a flat bottom
    grey &= ~(dist <= D1)
    grey &= ~((TT > TIP - 0.5) & (np.abs(SS) < SPLIT))                    # navy line splitting front/back wings
    ii = np.clip(((t - T_[0]) / st).astype(int), 0, len(T_) - 1); jj = np.clip(((sa - S_[0]) / st).astype(int), 0, len(S_) - 1)
    valid = (np.abs(ang) < np.radians(150)) & (t > -6)
    ring = valid & grey[ii, jj]; cap = valid & drop[ii, jj]
    # chest/back band carries on over the armhole into the wing on that side (front: t range where the front band meets the
    # armhole; back: same for the back band), from the armhole round to the wing, keeping the navy outline round the green
    for zs, xin in ((1, XIN_F), (-1, XIN_B)):
        sm = panel & ((Z > 0) if zs > 0 else (Z < 0)) & band(xin) & (ax > X_ARM - 0.6) & ((X > 0) if sg == 1 else (X < 0))
        if sm.sum() < 5: continue
        tb = tl(pos[sm]); b0, b1 = np.percentile(tb, 3), np.percentile(tb, 97)
        con = (t >= b0) & (t < b1) & (sa * zs > W0 * 0.5) & (np.abs(ang) < np.radians(175)) & ~drop[ii, jj]
        con &= ~((ndi.distance_transform_edt(~drop) * st)[ii, jj] <= D1)
        print('   connector', zs, round(b0, 2), round(b1, 2), con.sum()); ring |= con
    rr, cc = np.nonzero(side)
    R[rr[ring], cc[ring]] = True
    G[rr[cap], cc[cap]] = True
    print('side', sg, 'ring t', round(t_lo, 2), round(t_hi, 2))
# ---- islands: exact mirror (u -> 1023-u) of the master island so both sleeves are identical ----
isl_rows = slice(85, 505)
# (no UV mirroring: each sleeve is already built from its own 3D positions; the UV layout is not exactly symmetric)
# ---- swoosh: the navy swoosh from your original sleeve art, centred in each green cap ----
orig0 = np.asarray(Image.open(f'{C}/stock/uniform_shoulder_11__shoulder_color.png').convert('RGB'))
eye = orig0[250:420, :512, 1] > 128
hole = ndi.binary_fill_holes(eye) & ~eye; lab, n = ndi.label(hole)
big = max(range(1, n + 1), key=lambda i: (lab == i).sum()); ys, xs = np.nonzero(lab == big)
SW = (lab == big)[ys.min():ys.max() + 1, xs.min():xs.max() + 1]
for half in (slice(0, 512), slice(512, 1024)):
    cap = G[isl_rows, half]; cy, cx = [int(v) for v in ndi.center_of_mass(cap)]
    sw = SW if half.start == 0 else SW[:, ::-1]
    hy, hx = np.nonzero(sw); G[85 + cy - sw.shape[0] // 2 + hy, half.start + cx - sw.shape[1] // 2 + hx] = False
# ---- collar: green trim with 12 feathers per side (rows 20..70), back seam (160) to the V (470) ----
orig = np.asarray(Image.open(f'{C}/stock/uniform_shoulder_11__shoulder_color.png').convert('RGB'))
o1 = orig[20:70, :512, 1] > 128
bandc = ndi.binary_fill_holes(ndi.binary_closing(o1, iterations=3)); holes = bandc & ~o1
lab, n = ndi.label(holes); sizes = ndi.sum(holes, lab, range(1, n + 1)); k = int(np.argsort(sizes)[len(sizes) // 2]) + 1
ys, xs = np.nonzero(lab == k); chev = (lab == k)[ys.min():ys.max() + 1, xs.min():xs.max() + 1]
by = np.nonzero(bandc.any(1))[0]; strip = np.zeros((50, 512), bool); x0, x1 = 160, 470
strip[by.min():by.max() + 1, x0:x1] = True; cy = (by.min() + by.max()) // 2; hy, hx = np.nonzero(chev)
for i in range(12):
    cx = int(x0 + (i + 0.5) * (x1 - x0) / 12); strip[cy - chev.shape[0] // 2 + hy, cx - chev.shape[1] // 2 + hx] = False
G[20:70, :512] |= strip; G[20:70, 512:] |= strip[:, ::-1]
# ---- wordmark: letters from your art, centred on the player's left (+x) chest band ----
old = orig[..., 0] > 128
reg = (slice(590, 690), slice(780, 1024)); bandr = old[reg]
fill = ndi.binary_fill_holes(ndi.binary_closing(bandr, iterations=6)) & ~bandr
lab, n = ndi.label(fill); comps = []
for i in range(1, n + 1):
    comp = lab == i; sz = comp.sum()
    if 8 <= sz < 400: cy_, cx_ = ndi.center_of_mass(comp); comps.append((cx_, cy_, i))
comps.sort(); groups = [[comps[0]]]
for c in comps[1:]:                                           # letters sit in one tight row: keep the biggest run
    if c[0] - groups[-1][-1][0] < 22 and abs(c[1] - groups[-1][-1][1]) < 8: groups[-1].append(c)
    else: groups.append([c])
best = max(groups, key=len); letters = np.isin(lab, [c[2] for c in best])
print('wordmark glyph pieces', len(best), 'of', len(comps))
ly, lx = np.nonzero(letters); L = letters[ly.min():ly.max() + 1, lx.min():lx.max() + 1]
# letters placed in 3D band coordinates (x along the band, height above the band's bottom edge), so they sit level
tgt = panel & (Z > 0) & (X > 0) & band(XIN_F)
xe = np.percentile(ax[tgt], 99)                              # where the chest part of the band ends (the rest is on the sleeve)
WM_X0, WM_X1 = XIN_F + 1.4, xe - 0.4
print('chest band x', XIN_F, '->', round(xe, 1))
ylo = Y0 + SLOPE * (ax - XIN_F); yrel = Y - ylo
WM_X0, WM_X1 = XIN_F + 2.4, xe - 1.0
WM_H = (WM_X1 - WM_X0) * L.shape[0] / L.shape[1]             # keep the letters' aspect
if WM_H > 0.48 * HB:                                          # cap the height, shrink the span around its centre
    c_ = (WM_X0 + WM_X1) / 2; half = 0.48 * HB * L.shape[1] / L.shape[0] / 2; WM_X0, WM_X1, WM_H = c_ - half, c_ + half, 0.48 * HB
y0w = (HB - WM_H) / 2
u_ = (ax - WM_X0) / (WM_X1 - WM_X0); v_ = 1 - (yrel - y0w) / WM_H
inb = tgt & (u_ >= 0) & (u_ < 1) & (v_ >= 0) & (v_ < 1)
iy = np.clip((v_[inb] * L.shape[0]).astype(int), 0, L.shape[0] - 1); ix = np.clip((u_[inb] * L.shape[1]).astype(int), 0, L.shape[1] - 1)
rr, cc = np.nonzero(inb); hit = L[iy, ix]; R[rr[hit], cc[hit]] = False
print('wordmark height cm', round(WM_H, 2), 'band', HB)
o = np.zeros((H, W, 3), np.uint8); o[R, 0] = 255; o[G & ~R, 1] = 255
Image.fromarray(o).save(sys.argv[1]); print('ok')
