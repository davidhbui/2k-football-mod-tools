"""Maye likeness head: a game head (donor) recoloured toward the user's photos (skin / hair colour) and widened
through the cheeks / jaw, rebuilt as a package and installed in place of player_head_id_7600 (the face+hair id
the user's roster gives Maye).  Usage: build(donor, variant) -> (package bytes, report)."""
import sys, struct
from pathlib import Path
import numpy as np
from PIL import Image
HERE = Path(__file__).resolve().parent
TEX = Path('/sessions/affectionate-busy-carson/mnt/2k8Textures')
sys.path[:0] = [str(HERE), str(TEX), str(HERE.parent / 'tc' / 'apf_stadium_toolchain' / 'tools'), str(HERE.parents[1] / 'tools')]
import uniform_numbers as U          # noqa  (box mips + xbox_digit_patch)
XD = U.XD
import apf_pkg_build as B, apf_inner, apf_scene
from build_xbox_gallery import decode_base
IDX = Path('/sessions/affectionate-busy-carson/mnt/test folder/0A')

SKIN = np.array([222.0, 164.0, 138.0])     # user photos: forehead / cheeks (studio + sideline average)
HAIR = np.array([96.0, 74.0, 56.0])        # medium brown, lighter tips
WIDEN = 0.07                               # cheeks / jaw wider (photos: broad lower face)
SKIN_GAIN_MAX = 1.35


def _bc3_all_levels(base, md, image):
    import apf_xenos_mip_layout as L, apf_uniform_mip_patch as BC
    locs = L.derive_layout(dict(md)); tex = base
    for loc in locs:
        lin = L.extract_linear_bc3(tex, loc); cur = BC._decode_linear_bc3(lin, loc)
        want = image if (loc.width, loc.height) == image.size else image.resize((loc.width, loc.height), Image.BOX)
        enc, idx = BC._encode_changed_blocks(lin, cur, want.convert('RGBA').tobytes(), loc)
        if idx:
            tex = L.insert_linear_bc3(tex, loc, enc)
    return tex


def _shave(img, box):
    """remove facial hair inside box (x0, y0, x1, y1, texels): texels clearly darker than the local skin are
    inpainted from their surroundings."""
    import cv2
    a = np.asarray(img.convert('RGBA')).copy(); rgb = np.ascontiguousarray(a[..., :3])
    x0, y0, x1, y1 = box
    lum = rgb.astype(float).mean(-1); med = cv2.medianBlur(rgb, 31).astype(float).mean(-1)
    m = np.zeros(lum.shape, np.uint8); sub = (lum < med - 18)
    m[y0:y1, x0:x1] = sub[y0:y1, x0:x1]
    m = cv2.dilate(m, np.ones((5, 5), np.uint8))
    out = cv2.inpaint(rgb, m * 255, 6, cv2.INPAINT_TELEA)
    a[..., :3] = out
    return Image.fromarray(a, 'RGBA')


def _transfer(img, target, mask, gmax=SKIN_GAIN_MAX):
    a = np.asarray(img.convert('RGBA')).astype(float)
    m = a[..., :3][mask].mean(0)
    g = np.clip(target / np.maximum(m, 1), 1 / gmax, gmax)
    a[..., :3] = np.clip(a[..., :3] * g, 0, 255)
    return Image.fromarray(a.astype(np.uint8), 'RGBA'), m, g


def _warp_head(d, widen=WIDEN):
    out = bytearray(d)
    sc = apf_scene.parse_scene_system_part(d, outer_index=0, inner_index=0)
    n = [x for x in sc['nodes'] if x['meshes']][0]; m = n['meshes'][0]; V = m['vertex_count']; st = m['streams'][0]
    C = np.array(m['position']['center']); S = np.array(m['position']['scale'])
    raw = np.frombuffer(d, '>i2', V * 4, st['start']).reshape(-1, 4).astype(float)
    P = raw[:, :3] / 32767 * S + C
    y, z = P[:, 1], P[:, 2]
    def sm(t):
        t = np.clip(t, 0, 1); return t * t * (3 - 2 * t)
    wy = sm((y - 2.5) / 3.0) * sm((14.0 - y) / 4.0)          # 0 at the neck seam (y <= 2.5) and at the eyes
    wz = sm((z + 2.0) / 5.0)                                   # front / sides of the face, not the back of the skull
    Q = P.copy(); Q[:, 0] = P[:, 0] * (1 + widen * wy * wz)
    q = np.round((Q - C) / S * 32767)
    assert np.abs(q).max() <= 32767
    for i in np.nonzero(np.abs(Q[:, 0] - P[:, 0]) > 1e-4)[0]:
        struct.pack_into('>h', out, st['start'] + i * 8, int(q[i, 0]))
    return bytes(out), int((np.abs(Q[:, 0] - P[:, 0]) > 1e-4).sum())


def build(donor, recolor=True, widen=WIDEN, preview_dir=None, skin=None, hair=None, skin_mask='light', shave=None, jaw=None):
    name = f'player_head_id_{donor}.iff'
    e, rec, raw, blocks = B.read_source(IDX, name)
    files = {f.name: f for f in rec.files}
    sw, rep = {}, {'donor': donor}
    def part(p): return blocks[p.block_index][p.offset:p.offset + p.length]
    if recolor:
        for nm, target in (('face', SKIN if skin is None else np.array(skin, float)), ('hair', HAIR if hair is None else np.array(hair, float))):
            if nm not in files: continue
            f = files[nm]; md = apf_inner.parse_txtr_metadata(part(f.parts[0])); base = part(f.parts[-1])
            w, h, rgba = decode_base(apf_inner, md, base); img = Image.frombytes('RGBA', (w, h), rgba)
            a = np.asarray(img).astype(float)
            if nm == 'face':
                lum = a[..., :3].mean(-1); mask = (lum > (90 if skin_mask == 'light' else 45)) & (a[..., 0] > a[..., 2] + 15)    # skin-coloured texels
            else:
                mask = a[..., 3] > 128
            if nm == 'face' and shave is not None:
                img = _shave(img, shave)
            new, mean0, gain = _transfer(img, target, mask, SKIN_GAIN_MAX if nm == 'face' else 2.2)
            rep[nm] = {'mean_before': mean0.round(1).tolist(), 'gain': gain.round(3).tolist()}
            if preview_dir: new.save(Path(preview_dir) / f'{donor}_{nm}.png')
            data = XD._encode_all_levels(nm, base, md, new, mode='box')[0] if nm == 'face' else _bc3_all_levels(base, md, new)
            assert len(data) == len(base)
            sw[(nm, 'TXTR', len(f.parts) - 1)] = data
    if jaw:
        f = files['hi_head']; nd, moved = square_jaw(part(f.parts[0]), **jaw)
        sw[('hi_head', 'SCNE', 0)] = nd; rep['jaw_vertices'] = moved
    elif widen:
        f = files['hi_head']; nd, moved = _warp_head(part(f.parts[0]), widen)
        sw[('hi_head', 'SCNE', 0)] = nd; rep['widened_vertices'] = moved
        if preview_dir: (Path(preview_dir) / f'{donor}_hi_head.scne').write_bytes(nd)
    pkg, r2 = B.build_package(IDX, name, sw)
    B.verify_package(pkg, IDX, name, sw)
    return pkg, rep


def _sm(t):
    t = np.clip(t, 0, 1); return t * t * (3 - 2 * t)


def square_jaw(d, chin=0.55, jaw=0.14, chin_drop=0.4):
    """Square jaw + chin (Gonzalez): the narrow front of the chin (y 2.5-6.5, z > 9) is widened toward a flat
    front, the jaw angle (y 3-8, z 1-10) pushed out, the chin bottom flattened slightly down.  Neck seam (y < 2)
    and everything above the mouth untouched."""
    out = bytearray(d)
    sc = apf_scene.parse_scene_system_part(d, outer_index=0, inner_index=0)
    n = [x for x in sc['nodes'] if x['meshes']][0]; m = n['meshes'][0]; V = m['vertex_count']; st = m['streams'][0]
    C = np.array(m['position']['center']); S = np.array(m['position']['scale'])
    P = np.frombuffer(d, '>i2', V * 4, st['start']).reshape(-1, 4)[:, :3].astype(float) / 32767 * S + C
    x, y, z = P.T
    ax = np.abs(x)
    wy_low = _sm((y - 2.0) / 1.2) * _sm((8.0 - y) / 2.5)
    # chin front: add width that falls off with |x| (flat front instead of a point)
    wf = _sm((z - 8.5) / 3.0) * wy_low * _sm((7.0 - y) / 2.0)
    dx_chin = np.sign(x) * chin * 3.0 * wf * _sm(1 - ax / 6.0) * np.clip(ax / 1.5, 0, 1)
    # jaw angle out
    wj = _sm((y - 2.5) / 1.5) * _sm((9.0 - y) / 2.5) * _sm((z - 0.5) / 2.0) * _sm((11.0 - z) / 3.0)
    dx_jaw = x * jaw * wj
    dy = -chin_drop * wf * _sm((4.5 - y) / 1.5)
    Q = P.copy(); Q[:, 0] += dx_chin + dx_jaw; Q[:, 1] += dy
    q = np.round((Q - C) / S * 32767); assert np.abs(q).max() <= 32767
    mv = np.nonzero(np.abs(Q - P).max(1) > 1e-4)[0]
    for i in mv:
        struct.pack_into('>3h', out, st['start'] + i * 8, *map(int, q[i]))
    return bytes(out), len(mv)


def narrow_face(d, k=0.08):
    """front of the face (z > 1) narrower by k; neck seam (y < 2) and back of the skull untouched."""
    out = bytearray(d)
    sc = apf_scene.parse_scene_system_part(d, outer_index=0, inner_index=0)
    n = [x for x in sc['nodes'] if x['meshes']][0]; m = n['meshes'][0]; V = m['vertex_count']; st = m['streams'][0]
    C = np.array(m['position']['center']); S = np.array(m['position']['scale'])
    P = np.frombuffer(d, '>i2', V * 4, st['start']).reshape(-1, 4)[:, :3].astype(float) / 32767 * S + C
    Q = P.copy(); Q[:, 0] = P[:, 0] * (1 - k * narrow_w(P[:, 1], P[:, 2]))
    q = np.round((Q - C) / S * 32767)
    for i in np.nonzero(np.abs(Q - P).max(1) > 1e-4)[0]:
        struct.pack_into('>3h', out, st['start'] + i * 8, *map(int, q[i]))
    return bytes(out)


def narrow_w(y, z):
    return _sm((z - 1.0) / 4.0) * _sm((y - 2.0) / 1.5)


def photo_project(scene, face_rgba, photo_rgb, L_render, L_photo, face_mask, exclude=(), feather=6):
    """Project a frontal photo into the face texture.
    scene: hi_head bytes (final geometry); face_rgba: PIL texture; photo_rgb: PIL photo;
    L_render: [(x_cm, y_cm)], L_photo: [(px, py)] corresponding landmarks; face_mask: bool array over the photo
    (pixels allowed to project); exclude: [(cx, cy, rx, ry)] render-space ellipses kept from the original texture.
    Returns (new texture PIL, weight map over the texture)."""
    import cv2, tempfile, os
    from scipy.interpolate import RBFInterpolator
    sys.path.insert(0, str(HERE / 'player_tools'))
    import head_render as H, face_project as FP
    td = tempfile.mkdtemp(); os.makedirs(td + '/h', exist_ok=True)
    open(td + '/h/hi_head.scne', 'wb').write(scene); face_rgba.save(td + '/h/face.png')
    H_load = H.load.__code__
    P, UV, dr, _ = H.load.__wrapped__(td + '/h') if hasattr(H.load, '__wrapped__') else _load_dir(td + '/h')
    uvb, nz, zb = FP.raster(P, UV, dr[0][2])
    Hh, W = nz.shape
    yy, xx = np.mgrid[0:Hh, 0:W]
    xcm = xx / FP.SC + FP.X0; ycm = FP.Y0 - yy / FP.SC
    tps = RBFInterpolator(np.array(L_render, float), np.array(L_photo, float), kernel='thin_plate_spline', smoothing=0.5)
    ok = ~np.isnan(uvb[..., 0]) & (ycm > 1.8)
    pts = np.stack([xcm[ok], ycm[ok]], 1)
    pp = tps(pts)
    ph = np.asarray(photo_rgb.convert('RGB')).astype(np.float32)
    fm = cv2.GaussianBlur(face_mask.astype(np.float32), (0, 0), feather)
    from scipy.ndimage import map_coordinates
    crd = [pp[:, 1], pp[:, 0]]
    pc = np.stack([map_coordinates(ph[..., c], crd, order=1, mode='nearest') for c in range(3)], 1)
    pm = map_coordinates(fm, crd, order=1, mode='constant', cval=0.0)
    w = pm * np.clip((nz[ok] - 0.3) / 0.35, 0, 1)
    for cx, cy, rx, ry in exclude:
        r = np.sqrt(((pts[:, 0] - cx) / rx) ** 2 + ((pts[:, 1] - cy) / ry) ** 2)
        w = w * np.clip((r - 1.0) / 0.35, 0, 1)
    T = np.asarray(face_rgba.convert('RGBA')).astype(np.float32); th, tw = T.shape[:2]
    u = np.clip(((uvb[ok, 0] % 1) * tw).astype(int), 0, tw - 1); v = np.clip(((uvb[ok, 1] % 1) * th).astype(int), 0, th - 1)
    acc = np.zeros((th, tw, 3)); wacc = np.zeros((th, tw)); cnt = np.zeros((th, tw))
    np.add.at(acc, (v, u), pc * w[:, None]); np.add.at(wacc, (v, u), w); np.add.at(cnt, (v, u), 1)
    col = acc / np.maximum(wacc[..., None], 1e-6); wt = wacc / np.maximum(cnt, 1)
    # fill texels the raster missed (dilate)
    hole = (cnt == 0)
    for _ in range(3):
        k = np.ones((3, 3), np.float32)
        s_c = np.stack([cv2.filter2D((col[..., c] * (~hole)).astype(np.float32), -1, k) for c in range(3)], -1)
        s_w = cv2.filter2D((wt * (~hole)).astype(np.float32), -1, k); s_n = cv2.filter2D((~hole).astype(np.float32), -1, k)
        fill = hole & (s_n > 0)
        col[fill] = s_c[fill] / s_n[fill][:, None]; wt[fill] = s_w[fill] / s_n[fill]; hole = hole & ~fill
    wt = cv2.GaussianBlur(wt.astype(np.float32), (0, 0), 1.0)
    # colour-match the untouched texture to the projected skin
    sel = wt > 0.8
    gain = col[sel].mean(0) / np.maximum(T[..., :3][sel].mean(0), 1)
    base = np.clip(T[..., :3] * gain, 0, 255)
    out = T.copy(); out[..., :3] = base * (1 - wt[..., None]) + col * wt[..., None]
    from PIL import Image as _I
    return _I.fromarray(np.clip(out, 0, 255).astype(np.uint8), 'RGBA'), wt, gain


def _load_dir(D):
    import head_render as H
    import builtins
    old = H.load
    d = open(D + '/hi_head.scne', 'rb').read()
    sc = apf_scene.parse_scene_system_part(d, outer_index=0, inner_index=0)
    from apf_scne_mesh_writer import expand_strip
    n = [x for x in sc['nodes'] if x['meshes']][0]; m = n['meshes'][0]; V = m['vertex_count']
    P = np.frombuffer(d, '>i2', V * 4, m['streams'][0]['start']).reshape(-1, 4)[:, :3] / 32767 * np.array(m['position']['scale']) + np.array(m['position']['center'])
    S1 = np.frombuffer(d, '>i2', V * 12, m['streams'][1]['start']).reshape(-1, 12); UV = np.stack([S1[:, 3], S1[:, 7]], 1) / 16384
    idx = struct.unpack_from(f">{n['index_count']}H", d, n['index_offset']); draws = []
    for k in range(n['draw_record_count']):
        w = struct.unpack_from('>12I', d, n['draw_record_offset'] + k * 0x30)
        t = np.array([x for x in expand_strip(list(idx[w[1]:w[1] + w[2]])) if len(set(x)) == 3]).reshape(-1, 3); t = t[(t < V).all(1)]
        draws.append((k, w[8], t))
    return P, UV, draws, None


def fit_head(d, scale=1.0, sx=1.0, pivot=(0.0, 11.0, 1.5), neck=(1.5, 5.0), brow=0.0):
    """Uniform scale about pivot (x additionally * sx), tapering to none at the neck seam (y < neck[0], full by
    neck[1]).  brow > 0 flattens a sharp brow ridge (z pulled back by up to brow cm, y 14.8-17.5, |x| < 6)."""
    out = bytearray(d)
    sc = apf_scene.parse_scene_system_part(d, outer_index=0, inner_index=0)
    n = [x for x in sc['nodes'] if x['meshes']][0]; m = n['meshes'][0]; V = m['vertex_count']; st = m['streams'][0]
    C = np.array(m['position']['center']); S = np.array(m['position']['scale'])
    P = np.frombuffer(d, '>i2', V * 4, st['start']).reshape(-1, 4)[:, :3].astype(float) / 32767 * S + C
    w = _sm((P[:, 1] - neck[0]) / (neck[1] - neck[0]))[:, None]
    piv = np.array(pivot)
    k = np.array([scale * sx, scale, scale])
    Q = P + ((piv + (P - piv) * k) - P) * w
    if brow:
        y, z, ax = P[:, 1], P[:, 2], np.abs(P[:, 0])
        wb = _sm((y - 14.6) / 0.8) * _sm((17.6 - y) / 1.4) * _sm((6.5 - ax) / 2.0) * _sm((z - 11.0) / 2.0)
        Q[:, 2] -= brow * wb
    q = np.round((Q - C) / S * 32767); assert np.abs(q).max() <= 32767
    for i in range(V):
        struct.pack_into('>3h', out, st['start'] + i * 8, *map(int, q[i]))
    from apf_scne_mesh_writer import bounding_sphere
    c_, r_ = bounding_sphere(Q)
    struct.pack_into('>f', out, n['offset'] + 0x10, float(r_)); struct.pack_into('>3f', out, n['offset'] + 0x30, *c_)
    return bytes(out)
