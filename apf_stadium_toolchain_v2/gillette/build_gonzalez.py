import sys, numpy as np, cv2
sys.path[:0] = ['.', 'player_tools', '../tc/apf_stadium_toolchain/tools']
import head_likeness as HL, likeness2 as L2, apf_pkg_build as B, apf_inner
from build_xbox_gallery import decode_base
from PIL import Image
K = float(sys.argv[1]) if len(sys.argv) > 1 else 0.12
PHOTO = '/sessions/affectionate-busy-carson/mnt/uploads/7aa5a381-30fd-4cbb-b958-b0e495e461e8-1792688925486_image.png'
DONOR = int(sys.argv[2]) if len(sys.argv) > 2 else 7904
name = f'player_head_id_{DONOR}.iff'
e, rec, raw, blocks = B.read_source(HL.IDX, name); files = {f.name: f for f in rec.files}
part = lambda p: blocks[p.block_index][p.offset:p.offset + p.length]
d0 = part(files['hi_head'].parts[0])
d1 = d0 if DONOR != 7904 else HL.square_jaw(d0, chin=0.85, jaw=0.2, chin_drop=0.8)[0]
f = lambda P: L2.scale_pts(L2.widen_features(P, k=K))
d2, P1, Q = L2.apply(d1, f, rigid_draws=(4, 5, 6, 7))
open(f'/tmp/gs/like/gz_{DONOR}.scne', 'wb').write(d2)
# landmarks (square-jaw geometry) -> through the warp
Lsq = [(-2.95, 15.0), (2.95, 15.0), (0, 11.0), (0, 8.3), (-2.9, 8.3), (2.9, 8.3), (0, 2.6), (-3.2, 16.4), (3.2, 16.4),
       (-7.0, 11.0), (7.0, 11.0), (-6.6, 5.0), (6.6, 5.0), (0, 20.5)]
if DONOR == 7854:   # measured: eyes x 3.23 y 14.9, nose tip 11.03, chin 0.6, face half-width 8.5
    Lsq = [(x * 1.09, y - 0.1 if y > 14 else (y - 0.5 if y > 4 else y - 0.7)) for x, y in Lsq]
n_, st_, C_, S_, Pf, dr = L2.load(d1); face = Pf[dr[0][5]:dr[0][5] + dr[0][6]]
pts = []
for x, y in Lsq:
    near = face[(np.abs(face[:, 0] - x) < 1.0) & (np.abs(face[:, 1] - y) < 1.0)]
    z = near[:, 2].max() if len(near) else 12.0
    pts.append((x, y, z))
pts = np.array(pts); Lr = [tuple(map(float, p[:2])) for p in f(pts)]
crop = lambda p: (p[0] / 3 + 100, p[1] / 3 + 40)
Lp = [crop(p) for p in [(228, 365), (390, 362), (308, 462), (312, 525), (215, 520), (410, 522), (318, 690), (215, 320), (400, 318), (148, 450), (490, 450), (165, 600), (478, 600), (308, 200)]]
ph = Image.open(PHOTO).convert('RGB'); a = np.asarray(ph).astype(int); r, g, b = a[..., 0], a[..., 1], a[..., 2]
skin = ((r > 90) & (r > g + 8) & (g > b - 5) & (r < 250)).astype(np.uint8)
skin = cv2.morphologyEx(skin, cv2.MORPH_OPEN, np.ones((3, 3), np.uint8))
nl, lab, stt, _ = cv2.connectedComponentsWithStats(skin); big = 1 + np.argmax(stt[1:, 4]); m = (lab == big).astype(np.uint8)
cnts, _ = cv2.findContours(m, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_NONE); fm = np.zeros_like(m); cv2.drawContours(fm, cnts, -1, 1, -1)
fm[300:] = 0; fm = cv2.erode(fm, np.ones((7, 7), np.uint8))
lum = a.mean(-1); band = np.zeros_like(fm, bool); band[:int(345 / 3 + 40)] = True
brow = np.zeros_like(fm, bool)
for x0, y0, x1, y1 in ((175, 295, 280, 345), (340, 295, 450, 345)): brow[int(y0 / 3 + 40):int(y1 / 3 + 40), int(x0 / 3 + 100):int(x1 / 3 + 100)] = True
dark = cv2.dilate(((lum < 95) & band & ~brow).astype(np.uint8), np.ones((7, 7), np.uint8)).astype(bool); fm[dark] = 0
ff = files['face']; md = apf_inner.parse_txtr_metadata(part(ff.parts[0])); base = part(ff.parts[-1])
w, h, rgba = decode_base(apf_inner, md, base); img = Image.frombytes('RGBA', (w, h), rgba)
img = HL._shave(img, (205, 262, 312, 300)) if DONOR == 7904 else img
aa = np.asarray(img).astype(float); lm = aa[..., :3].mean(-1); mask = (lm > 45) & (aa[..., 0] > aa[..., 2] + 15)
img, _, _ = HL._transfer(img, np.array([206.0, 144, 108]), mask)
mx, my = Lr[3]
new, wt, gain = HL.photo_project(d2, img, ph, Lr, Lp, fm.astype(bool), exclude=[(mx, my, 3.3 * (1 + K), 0.9)])
A = np.asarray(new).astype(float); A[..., :3] *= np.array([0.84, 0.80, 0.78])
new = Image.fromarray(A.clip(0, 255).astype(np.uint8), 'RGBA'); new.save(f'/tmp/gs/like/gz_{DONOR}_face.png')
sw = {('face', 'TXTR', len(ff.parts) - 1): HL.XD._encode_all_levels('face', base, md, new, mode='box')[0]}
fn = files['face_nm']; md2 = apf_inner.parse_txtr_metadata(part(fn.parts[0])); base2 = part(fn.parts[-1])
w2, h2, rgba2 = decode_base(apf_inner, md2, base2); N = np.asarray(Image.frombytes('RGBA', (w2, h2), rgba2)).astype(float)
kk = cv2.resize(wt.astype(np.float32), (w2, h2))[..., None] * 0.75; N[..., :2] = N[..., :2] * (1 - kk) + 128 * kk
sw[('face_nm', 'TXTR', len(fn.parts) - 1)] = HL.XD._encode_all_levels('face_normal', base2, md2, Image.fromarray(N.astype(np.uint8), 'RGBA'), mode='box')[0]
sw[('hi_head', 'SCNE', 0)] = d2
pkg, _ = B.build_package(HL.IDX, name, sw); B.verify_package(pkg, HL.IDX, name, sw)
open(f'/tmp/gs/like/gz_{DONOR}.pkg', 'wb').write(pkg); print('ok', len(pkg), 'eyes', Lr[0], Lr[1])
