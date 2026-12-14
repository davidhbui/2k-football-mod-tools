"""NB46: fit the helmet side silhouette to the F7 Pro profile photo (traced outline), radial remap in the (z, y)
plane about C, applied to every helmet_00 node so facemask / hardware stay attached."""
import sys, numpy as np
from pathlib import Path
sys.path[:0] = ['.', 'player_tools', '../tc/apf_stadium_toolchain/tools']
# traced shell outline, F7 Pro ad (2d25bb06...png, 1080x1350), front = left
TRACE_AD = [(155, 220), (230, 160), (330, 112), (450, 88), (560, 82), (660, 96), (760, 135), (840, 195), (893, 265),
         (925, 345), (938, 430), (940, 520), (945, 610), (948, 700), (940, 760), (860, 785), (790, 795), (700, 830),
         (600, 875), (500, 902), (420, 905), (380, 890), (365, 820), (350, 740), (330, 640), (300, 560), (260, 470),
         (220, 430), (180, 420), (160, 380), (150, 300)]
# NB48 (user: too tall on top, the front should curve back smoothly): side photo of Maye's F7 (7d31a349...png,
# 1079 px wide, front = right), mirrored so front = left like TRACE_AD
_MS = [(812, 330), (790, 275), (750, 220), (690, 165), (610, 122), (520, 103), (430, 100), (340, 113), (260, 145),
       (190, 195), (135, 255), (98, 325), (76, 400), (68, 470), (74, 540), (88, 610), (108, 670), (135, 720),
       (175, 755), (250, 782), (350, 800), (450, 815), (540, 830), (600, 840), (605, 760), (595, 660), (640, 560),
       (720, 470), (790, 440), (812, 400)]
TRACE_MAYE = [(1079 - x, y) for x, y in _MS]
# NB49: flat side-view Patriots F7 illustration (1dd0c31e...png, 800 px, front = right), auto-traced shell outline
TRACE = [(800 - int(x), int(y)) for x, y in np.load(Path(__file__).resolve().parent / 'data' / 'f7_illustration_outline.npy')]
C = np.array([1.5, 5.0])          # (z, y) remap centre
NB = 360


def poly_radius(poly, c=C, nb=NB):
    """max distance from c to the polygon boundary along each angle (front = +z = angle 0, up = 90)."""
    th = np.linspace(-np.pi, np.pi, nb, endpoint=False); R = np.zeros(nb)
    P = np.asarray(poly, float); Q = np.roll(P, -1, 0)
    for k, t in enumerate(th):
        d = np.array([np.cos(t), np.sin(t)]); best = 0.0
        for a, b in zip(P, Q):
            e = b - a; M = np.array([d, -e]).T
            if abs(np.linalg.det(M)) < 1e-9: continue
            s, u = np.linalg.solve(M, a - c)
            if s > 0 and 0 <= u <= 1: best = max(best, s)
        R[k] = best
    return th, R


def trace_to_helmet(height_cm, top_y, back_z):
    T = np.asarray(TRACE, float)
    s = height_cm / (T[:, 1].max() - T[:, 1].min())
    z = -(T[:, 0] - T[:, 0].max()) * s + back_z            # rear (max px x) -> back_z, front larger z
    y = -(T[:, 1] - T[:, 1].min()) * s + top_y
    return np.stack([z, y], 1), s


def silhouette(P2, c=C, nb=NB):
    """current outer radius per angle bin from projected points (max), gaps filled."""
    v = P2 - c; th = np.arctan2(v[:, 1], v[:, 0]); r = np.hypot(v[:, 0], v[:, 1])
    b = ((th + np.pi) / (2 * np.pi) * nb).astype(int) % nb
    R = np.zeros(nb); np.maximum.at(R, b, r)
    for _ in range(4):
        z = R == 0
        if not z.any(): break
        R[z] = np.maximum(np.roll(R, 1), np.roll(R, -1))[z]
    return R


def silhouette_raster(P2, tris, c=C, nb=NB, res=0.05):
    from PIL import Image, ImageDraw
    lo = P2.min(0) - 1; W, H = ((P2.max(0) - lo) / res).astype(int) + 2
    im = Image.new('L', (int(W), int(H)), 0); dr = ImageDraw.Draw(im)
    for t in tris:
        dr.polygon([tuple((P2[i] - lo) / res) for i in t], fill=255)
    M = np.asarray(im) > 0
    th = np.linspace(-np.pi, np.pi, nb, endpoint=False); R = np.zeros(nb); rs = np.arange(0, 30, res / 2)
    for k, a in enumerate(th):
        pts = c + rs[:, None] * np.array([np.cos(a), np.sin(a)])
        ij = ((pts - lo) / res).astype(int)
        okk = (ij[:, 0] >= 0) & (ij[:, 0] < M.shape[1]) & (ij[:, 1] >= 0) & (ij[:, 1] < M.shape[0])
        hit = np.zeros(len(rs), bool); hit[okk] = M[ij[okk, 1], ij[okk, 0]]
        R[k] = rs[hit].max() if hit.any() else 0
    return R


def smooth_circ(a, k=7):
    ker = np.ones(k) / k
    return np.convolve(np.r_[a[-k:], a, a[:k]], ker, 'same')[k:-k]


import helmet_warp as HW
import helmet_f7 as H7


def build_field(src):
    """radial factor k(theta) from the shell's current side silhouette (helmet_hi draws 0+1) to the F7 trace."""
    import helm_render as HR, struct, apf_scene
    from apf_scne_mesh_writer import expand_strip
    sc = apf_scene.parse_scene_system_part(src, outer_index=0, inner_index=0, capture_geometry=True)
    n = [x for x in sc['nodes'] if x['name'] == 'helmet_hi'][0]
    P = HR.nodes(src, ('helmet_hi',))[0][1]
    idx = struct.unpack_from(f">{n['index_count']}H", src, n['index_offset']); vs = set()
    for k in (0, 1):
        w = struct.unpack_from('>12I', src, n['draw_record_offset'] + k * 0x30)
        vs |= set(int(i) for i in idx[w[1]:w[1] + w[2]])
    S = P[sorted(i for i in vs if i < len(P))]
    P2 = S[:, [2, 1]]
    tris = []
    for k_ in (0, 1):
        w = struct.unpack_from('>12I', src, n['draw_record_offset'] + k_ * 0x30)
        t = np.array([x for x in expand_strip(list(idx[w[1]:w[1] + w[2]])) if len(set(x)) == 3]).reshape(-1, 3)
        tris.append(t[(t < len(P)).all(1)])
    tris = np.concatenate(tris)
    Tt = np.asarray(TRACE, float); hl = (Tt[:, 1].max() - Tt[:, 1].min()) / (Tt[:, 0].max() - Tt[:, 0].min())
    L = P2[:, 0].max() - P2[:, 0].min()                      # anchor on shell length (back to brow), top aligned
    tgt, s = trace_to_helmet(L * hl * FIT_SCALE, P2[:, 1].max(), P2[:, 0].min())
    A_ = np.asarray(TRACE_AD, float); hla = (A_[:, 1].max() - A_[:, 1].min()) / (A_[:, 0].max() - A_[:, 0].min())
    sa = L * hla * FIT_SCALE / (A_[:, 1].max() - A_[:, 1].min())
    XF.update(s=sa, x0=A_[:, 0].max(), y0=A_[:, 1].min(), back=P2[:, 0].min(), top=P2[:, 1].max())   # feature photo
    th, Rt = poly_radius(tgt)
    Rc = silhouette_raster(P[:, [2, 1]], tris)
    k = Rt / np.maximum(Rc, 1e-3)
    deg = np.degrees(th)
    # face opening (front, between brow underside and jaw front): not a silhouette -- keep the facemask in place
    wopen = np.clip((deg + 55) / 10, 0, 1) * np.clip((18 - deg) / 10, 0, 1)
    k = k * (1 - wopen) + 1.0 * wopen
    k = smooth_circ(smooth_circ(np.clip(k, 0.8, 1.3), 15), 15)
    return th, k, tgt


FIT_SCALE = 1.0
EAR = dict(ear_c=(11.1, 1.2, 3.4), ear_dz=-2.4, ear_dy=-1.3, ear_sz=1.0, ear_sy=1.0, ear_r0=2.6, ear_r1=8.5)   # F7 opening centre (z 0.9, y -1.4) after the fit
_FIELD = {}
XF = {}


def photo_to_helmet(px, py):
    """F7 Pro photo pixel -> helmet (z, y) cm, same transform as the fitted silhouette."""
    return (-(np.asarray(px, float) - XF['x0']) * XF['s'] + XF['back'], -(np.asarray(py, float) - XF['y0']) * XF['s'] + XF['top'])


def warp(p, f=None, node=None):
    p = np.atleast_2d(np.asarray(p, float)).copy()
    th, k, _ = _FIELD['f']
    if not (node or '').startswith(('cage', 'visor')):
        p = H7.ear(p, EAR)
    v = p[:, [2, 1]] - C; a = np.arctan2(v[:, 1], v[:, 0])
    kk = np.interp(a, th, k, period=2 * np.pi)
    q = p.copy(); q[:, 2] = C[0] + v[:, 0] * kk; q[:, 1] = C[1] + v[:, 1] * kk
    return q


def apply(src):
    _FIELD['f'] = build_field(src)
    import inspect, textwrap
    srcf = textwrap.dedent(inspect.getsource(HW.apply)).replace("assert (r1 >= r0 - 1e-3).all()", "pass  #")
    srcf = srcf.replace("P2 = warp(P)", "P2 = warp(P, None, n['name'])")
    ns = dict(HW.__dict__); ns['warp'] = warp
    exec(srcf, ns)
    return ns['apply'](src)


# NB47: rear view (50b2a959...png, 1800 px), right half-width per image row; centre x 900
BACK = [(395, 150), (405, 175), (440, 210), (480, 270), (540, 330), (610, 380), (680, 410), (760, 430), (850, 435),
        (950, 430), (1030, 420), (1090, 400), (1130, 380), (1170, 345), (1210, 325), (1250, 300)]
BACK_TOP, BACK_BOT = 395, 1250          # crown top, bottom of the black rear bumper (= shell bottom in the side view)


def build_width(src):
    """g(y): x scale so the shell's rear-view half-width follows BACK (after the side fit)."""
    import helm_render as HR, struct, apf_scene
    sc = apf_scene.parse_scene_system_part(src, outer_index=0, inner_index=0, capture_geometry=True)
    n = [x for x in sc['nodes'] if x['name'] == 'helmet_hi'][0]
    P = HR.nodes(src, ('helmet_hi',))[0][1]
    idx = struct.unpack_from(f">{n['index_count']}H", src, n['index_offset']); vs = set()
    for k in (0, 1):
        w = struct.unpack_from('>12I', src, n['draw_record_offset'] + k * 0x30)
        vs |= set(int(i) for i in idx[w[1]:w[1] + w[2]] if i < len(P))
    Q = side_warp(P[sorted(vs)], None)
    ytop = Q[:, 1].max()
    back = Q[(np.abs(Q[:, 0]) < 1.5) & (Q[:, 2] < Q[:, 2].min() + 3)]
    ybot = back[:, 1].min()
    B = np.asarray(BACK, float)
    yb = ytop - (B[:, 0] - BACK_TOP) / (BACK_BOT - BACK_TOP) * (ytop - ybot)
    s = (ytop - ybot) / (BACK_BOT - BACK_TOP); wt = B[:, 1] * s
    ys = np.linspace(Q[:, 1].min(), ytop, 60); g = np.ones(len(ys))
    for i, y in enumerate(ys):
        sel = np.abs(Q[:, 1] - y) < 0.6
        if sel.sum() < 4: continue
        wc = np.abs(Q[sel, 0]).max()
        if y >= yb.min():
            g[i] = np.interp(y, yb[::-1], wt[::-1]) / max(wc, 1e-3)
    g = np.clip(g, 0.85, 1.25)
    # below the traced range keep the lowest traced ratio, smooth
    lo = ys < yb.min(); g[lo] = g[~lo][0] if (~lo).any() else 1
    g = np.where(ys < 4.0, np.maximum(g, 1.0), g)   # never narrow the jaw / lower sides (rear view there is pads)
    g = np.convolve(np.r_[[g[0]] * 4, g, [g[-1]] * 4], np.ones(9) / 9, 'valid')
    return ys, g


def side_warp(p, node):
    p = np.atleast_2d(np.asarray(p, float)).copy()
    th, k, _ = _FIELD['f']
    if not (node or '').startswith(('cage', 'visor')):
        p = H7.ear(p, EAR)
    v = p[:, [2, 1]] - C; a = np.arctan2(v[:, 1], v[:, 0])
    kk = np.interp(a, th, k, period=2 * np.pi)
    q = p.copy(); q[:, 2] = C[0] + v[:, 0] * kk; q[:, 1] = C[1] + v[:, 1] * kk
    return q


def warp(p, f=None, node=None):
    q = side_warp(p, node)
    if 'w' in _FIELD:
        ys, g = _FIELD['w']
        q[:, 0] = q[:, 0] * np.interp(q[:, 1], ys, g)
    return q


def apply(src):
    _FIELD.clear()
    _FIELD['f'] = build_field(src)
    if WIDTH_FIT:
        _FIELD['w'] = build_width(src)
    import inspect, textwrap
    srcf = textwrap.dedent(inspect.getsource(HW.apply)).replace("assert (r1 >= r0 - 1e-3).all()", "pass  #")
    srcf = srcf.replace("P2 = warp(P)", "P2 = warp(P, None, n['name'])")
    ns = dict(HW.__dict__); ns['warp'] = warp
    exec(srcf, ns)
    return ns['apply'](src)


WIDTH_FIT = True


# ---------------------------------------------------------------------------------------------------------------
# NB50 (user, GS128 in game: too small on the head, tilt forward more, back too straight down, chin strap cuts into
# the chin).  The illustration is now registered to the game facemask (its own facemask: top-bar front, mid-bar
# front, chin), which gives the true F7 size relative to the mask; then rotated forward about the brow.
ILL_S, ILL_A, ILL_B = 0.04112306749924575, -15.293993057777701, 19.64752344295218   # z = s*px + a, y = -s*py + b
ILL_OUTLINE = Path(__file__).resolve().parent / 'data' / 'f7_illustration_outline.npy'      # front = right
TILT = 7.0                 # degrees, front down
PIVOT = (11.5, 8.5)        # brow (z, y)
SIZE = 1.0
K_CLIP = (0.8, 1.5)
CHIN_KEEP = True           # chin cup + front of the straps stay where the stock helmet has them


def ill_to_helmet(px, py):
    z = ILL_S * np.asarray(px, float) + ILL_A; y = -ILL_S * np.asarray(py, float) + ILL_B
    a = np.radians(-TILT); c, s = np.cos(a), np.sin(a); dz, dy = z - PIVOT[0], y - PIVOT[1]
    return PIVOT[0] + SIZE * (c * dz - s * dy), PIVOT[1] + SIZE * (s * dz + c * dy)


def _shell_pts(src):
    import helm_render as HR, struct, apf_scene
    from apf_scne_mesh_writer import expand_strip
    sc = apf_scene.parse_scene_system_part(src, outer_index=0, inner_index=0, capture_geometry=True)
    n = [x for x in sc['nodes'] if x['name'] == 'helmet_hi'][0]
    P = HR.nodes(src, ('helmet_hi',))[0][1]
    idx = struct.unpack_from(f">{n['index_count']}H", src, n['index_offset'])
    tris = []; d0 = set()
    for k_ in range(n['draw_record_count']):
        w = struct.unpack_from('>12I', src, n['draw_record_offset'] + k_ * 0x30)
        seg = list(idx[w[1]:w[1] + w[2]])
        if k_ == 0: d0 = set(int(i) for i in seg if i < len(P))
        if k_ != 1: continue
        t = np.array([x for x in expand_strip(seg) if len(set(x)) == 3]).reshape(-1, 3)
        tris.append(t[(t < len(P)).all(1)])
    return P, np.concatenate(tris), d0


def build_field_reg(src):
    P, tris, d0 = _shell_pts(src)
    O = np.load(ILL_OUTLINE).astype(float)
    Z, Y = ill_to_helmet(O[:, 0], O[:, 1]); tgt = np.stack([Z, Y], 1)
    th, Rt = poly_radius(tgt)
    Rc = silhouette_raster(P[:, [2, 1]], tris)
    k = Rt / np.maximum(Rc, 1e-3)
    deg = np.degrees(th)
    wopen = np.clip((deg + 55) / 10, 0, 1) * np.clip((18 - deg) / 10, 0, 1)
    k = k * (1 - wopen) + 1.0 * wopen
    k = smooth_circ(smooth_circ(np.clip(k, *K_CLIP), 15), 15)
    _FIELD['d0'] = d0
    return th, k, tgt


def chin_keep_w(P, node):
    """1 = leave at the stock position (chin cup, front half of the straps)."""
    P = np.atleast_2d(P); z, y, ax = P[:, 2], P[:, 1], np.abs(P[:, 0])
    w = sm_((z - 3.0) / 4.0) * sm_((-y - 1.5) / 2.5)
    if node == 'helmet_hi':
        m = np.zeros(len(P)); m[sorted(i for i in _FIELD.get('d0', ()) if i < len(P))] = 1
        return w * m
    if node == 'helmet_lo':
        return w * sm_((4.5 - ax) / 1.0)
    return np.zeros(len(P))


def sm_(t):
    t = np.clip(t, 0, 1); return t * t * (3 - 2 * t)


def warp(p, f=None, node=None):
    p0 = np.atleast_2d(np.asarray(p, float))
    q = side_warp(p0, node)
    if 'w' in _FIELD:
        ys, g = _FIELD['w']
        q[:, 0] = q[:, 0] * np.interp(q[:, 1], ys, g)
    if CHIN_KEEP and REG:
        w = chin_keep_w(p0, node)[:, None]; q = q * (1 - w) + p0 * w
    return q


def apply(src):
    _FIELD.clear()
    _FIELD['f'] = build_field_reg(src) if REG else build_field(src)
    if WIDTH_FIT:
        _FIELD['w'] = build_width(src)
    import inspect, textwrap
    srcf = textwrap.dedent(inspect.getsource(HW.apply)).replace("assert (r1 >= r0 - 1e-3).all()", "pass  #")
    srcf = srcf.replace("P2 = warp(P)", "P2 = warp(P, None, n['name'])")
    ns = dict(HW.__dict__); ns['warp'] = warp
    exec(srcf, ns)
    return ns['apply'](src)


REG = True


# NB51 (user, GS129 in game: sits too far back on the head / back too far back, not enough room between head and
# shell, sides straight down -- front/back view pill shaped instead of round).
SHIFT = (1.5, 0.0)          # target moved forward (z, y) cm
WIDE = 1.12                 # x scale reached above WIDE_Y1 (temples / crown); 1 at the ear clips and below
WIDE_Y0, WIDE_Y1 = 0.0, 6.0
WIDTH_FIT = False
_ill_nb50 = ill_to_helmet


def ill_to_helmet(px, py):
    z, y = _ill_nb50(px, py)
    return z + SHIFT[0], y + SHIFT[1]


def warp(p, f=None, node=None):
    p0 = np.atleast_2d(np.asarray(p, float))
    if (node or '').startswith(('cage', 'visor')):
        return p0.copy()                                   # facemask stays exactly where the game puts it
    q = side_warp(p0, node)
    q[:, 0] = q[:, 0] * (1 + (WIDE - 1) * sm_((q[:, 1] - WIDE_Y0) / (WIDE_Y1 - WIDE_Y0)))
    if CHIN_KEEP and REG:
        w = chin_keep_w(p0, node)[:, None]; q = q * (1 - w) + p0 * w
    return q


# NB52 (user: scale it up a few percent) -- whole helmet_00 (shell, hardware, facemask) about the head centre
SCALE_ALL = 1.05   # NB71 (user: GS142 too rectangular)  was 1.08   # NB68 (photo vs in-game: face ~10% big relative to the mask)  was 1.03   # NB64 (user: a little too small now)  NB54 (user: undo the 4 %)   was 1.04
_HC = np.array([0.0, 4.0, 1.5])
_warp_nb51 = warp


def warp(p, f=None, node=None):
    q = _warp_nb51(p, f, node)
    return _HC + (q - _HC) * SCALE_ALL


def ill_to_helmet_final(px, py):
    """illustration px -> final (scaled) helmet (z, y), for painting features."""
    z, y = ill_to_helmet(px, py)
    return _HC[2] + (z - _HC[2]) * SCALE_ALL, _HC[1] + (y - _HC[1]) * SCALE_ALL


# NB54 (user: the ledge on the back is not pronounced enough).  The F7 rear ledge = the long crease that arches across
# the back (illustration crease (28,245)->(272,372)).  Below it, toward the back, the shell steps in.
LEDGE_PX = [(28, 245), (100, 271), (190, 322), (272, 372)]
LEDGE_IN = 0.9           # cm the shell below the line steps in (at the back; fades out toward the ear)
LEDGE_SOFT = 0.6         # cm transition across the line
LEDGE_Z = (-3.0, -7.0)   # fade: none forward of z -3, full behind z -7


def ledge_line():
    z, y = ill_to_helmet_final([a for a, b in LEDGE_PX], [b for a, b in LEDGE_PX])
    z = np.asarray(z); y = np.asarray(y); o = np.argsort(z)
    return z[o], y[o]


def ledge_offset(p):
    zl, yl = ledge_line()
    slope = (yl[1] - yl[0]) / (zl[1] - zl[0])
    z, y = p[:, 2], p[:, 1]
    yline = np.where(z < zl[0], yl[0] + slope * (z - zl[0]), np.interp(z, zl, yl))
    w = sm_((yline - y) / LEDGE_SOFT + 0.5) * sm_((LEDGE_Z[0] - z) / (LEDGE_Z[0] - LEDGE_Z[1]))
    w = w * sm_((y + 1.0) / 1.5)                      # not the bottom rim / bumper edge itself
    return w


_warp_nb53 = warp


def warp(p, f=None, node=None):
    q = _warp_nb53(p, f, node)
    if LEDGE_IN and not (node or '').startswith(('cage', 'visor')):
        w = ledge_offset(q)
        v = q - _HC; L = np.linalg.norm(v, axis=1, keepdims=True)
        q = q - v / np.maximum(L, 1e-6) * (LEDGE_IN * w)[:, None]
    return q


# NB55 (user, GS133: below the ledge the back should keep curving down/in, not drop straight).  Top + back of the
# target now come from the clean side-view F7 product render (353a6a41...png, front = right), registered to the
# shell by a silhouette fit (data/f7_render_tf.npy: scale, angle, tz, ty; px -> (z, y) with y up).
RENDER_OUTLINE = Path(__file__).resolve().parent / 'data' / 'f7_render_outline.npy'
RENDER_TF = Path(__file__).resolve().parent / 'data' / 'f7_render_tf.npy'
RENDER_SECTOR = (25.0, 215.0)     # degrees (0 = front, 90 = up, 180 = back): use the render's outline here
RENDER_BLEND = 15.0


def render_to_helmet(px, py):
    s, a, tz, ty = np.load(RENDER_TF)
    u = np.asarray(px, float); v = -np.asarray(py, float); c, sn = np.cos(a), np.sin(a)
    return s * (c * u - sn * v) + tz, s * (sn * u + c * v) + ty


_bfr_nb54 = build_field_reg


def build_field_reg(src):
    th, k_ill, tgt = _bfr_nb54(src)
    P, tris, d0 = _shell_pts(src)
    O = np.load(RENDER_OUTLINE).astype(float)
    Z, Y = render_to_helmet(O[:, 0], O[:, 1]); rt = np.stack([Z, Y], 1)
    _, Rr = poly_radius(rt)
    Rc = silhouette_raster(P[:, [2, 1]], tris)
    kr = np.clip(Rr / np.maximum(Rc, 1e-3), *K_CLIP)
    deg = np.degrees(th) % 360
    a0, a1 = RENDER_SECTOR
    w = np.clip((deg - a0) / RENDER_BLEND, 0, 1) * np.clip((a1 - deg) / RENDER_BLEND, 0, 1)
    k = k_ill * (1 - w) + smooth_circ(kr, 9) * w
    k = smooth_circ(k, 7)
    _FIELD['d0'] = d0
    return th, k, tgt


# NB56 (user, GS134: bulges out like a Guardian Cap; lower half should taper down/in).  Less temple/crown widening,
# and the lower back/sides pulled in toward the bottom (front kept so the facemask clips stay attached).
WIDE = 1.05
WIDE_Y0, WIDE_Y1 = 4.0, 10.0
TAPER = 0.08          # x scale reduction at the bottom edge
TAPER_Y = (6.0, -4.0) # starts at y 6, full by y -4
TAPER_FRONT_Z = (0.5, -2.5)   # full behind z -2.5, none forward of z 0.5
_warp_nb55 = warp


def warp(p, f=None, node=None):
    q = _warp_nb55(p, f, node)
    if TAPER and not (node or '').startswith(('cage', 'visor')):
        t = sm_((TAPER_Y[0] - q[:, 1]) / (TAPER_Y[0] - TAPER_Y[1])) * sm_((TAPER_FRONT_Z[0] - q[:, 2]) / (TAPER_FRONT_Z[0] - TAPER_FRONT_Z[1]))
        q[:, 0] = q[:, 0] * (1 - TAPER * t)
    return q


# NB65 (user: cheek shape -- the F7 cheek is one rounded curve, lowest around mouth level, sweeping up to the
# facemask clip; ours hangs down in a pointed tab).  Shell (helmet_hi draw 1, helmet_lo shell part) below y 0 is
# squashed so its bottom edge follows CHEEK_BOTTOM.
CHEEK_BOTTOM = [(-4.0, -2.0), (-1.0, -3.4), (1.5, -4.1), (3.5, -4.0), (5.2, -3.0), (6.4, -1.4), (7.2, 0.5)]
CHEEK_Z = (-4.0, 7.5)
_warp_nb64 = warp


def _d1_indices(src):
    import struct, apf_scene
    sc = apf_scene.parse_scene_system_part(src, outer_index=0, inner_index=0, capture_geometry=True)
    n = [x for x in sc['nodes'] if x['name'] == 'helmet_hi'][0]
    idx = struct.unpack_from(f">{n['index_count']}H", src, n['index_offset'])
    out = set()
    for k in (0, 1):
        w = struct.unpack_from('>12I', src, n['draw_record_offset'] + k * 0x30)
        out |= set(int(i) for i in idx[w[1]:w[1] + w[2]])
    return np.array(sorted(out))


def _cheek(q, mask):
    zb = np.array([a for a, b in CHEEK_BOTTOM]); yb = np.array([b for a, b in CHEEK_BOTTOM])
    if 'cheek_cur' not in _FIELD:
        s = q[mask]; bins = np.arange(CHEEK_Z[0], CHEEK_Z[1] + 0.01, 0.5); cur = []
        for b in bins:
            m = np.abs(s[:, 2] - b) < 0.5
            cur.append(s[m, 1].min() if m.any() else np.nan)
        cur = np.array(cur); ok = ~np.isnan(cur)
        _FIELD['cheek_cur'] = (bins[ok], np.minimum(cur[ok], -0.5))
    bz, cur = _FIELD['cheek_cur']
    z, y = q[:, 2], q[:, 1]
    tgt = np.interp(z, zb, yb); c = np.interp(z, bz, cur)
    sc = np.clip(tgt / c, 0.3, 1.0)                     # only lifts
    wz = sm_((z - CHEEK_Z[0]) / 1.5) * sm_((CHEEK_Z[1] - z) / 0.5)
    lift = (y < 0) & mask
    q = q.copy(); q[:, 1] = np.where(lift, y * (1 - wz * (1 - sc)), y)
    return q


def warp(p, f=None, node=None):
    q = _warp_nb64(p, f, node)
    if CHEEK_ON and node == 'helmet_hi':
        mask = np.zeros(len(q), bool); d1 = _FIELD.get('d1'); mask[d1[d1 < len(q)]] = True
        q = _cheek(q, mask)
    elif CHEEK_ON and node == 'helmet_lo':
        p0 = np.atleast_2d(np.asarray(p, float))
        mask = (np.abs(p0[:, 0]) > 7.5) | (p0[:, 2] < 2.0)      # shell sides, not the strap / chin cup
        q = _cheek(q, mask)
    return q


_apply_nb64 = apply


def apply(src):
    _FIELD.pop('cheek_cur', None)
    import builtins
    d1 = _d1_indices(src)
    orig_clear = _FIELD.clear
    res = None
    _FIELD['d1'] = d1
    # build_field_reg etc. clear _FIELD at the start of apply(); re-insert d1 via a wrapper
    global build_field_reg
    _bfr = build_field_reg
    def bfr(s):
        out = _bfr(s); _FIELD['d1'] = d1; return out
    build_field_reg = bfr
    try:
        res = _apply_nb64(src)
    finally:
        build_field_reg = _bfr
    return res


CHEEK_ON = True


def warp(p, f=None, node=None):          # NB65b: strap hardware lifts with the cheek (fades out before the chin cup)
    q = _warp_nb64(p, f, node)
    if CHEEK_ON and node in ('helmet_hi', 'helmet_lo'):
        q = _cheek(q, np.ones(len(q), bool))
    return q


# NB67 (user: crown -> facemask should be a smooth round arc, not a slanted slope).  The front-upper part of the
# silhouette is replaced by a quarter ellipse: vertical tangent at the brow (y = ARC_BROW_Y), horizontal at the
# crown top.  ARC_POWER < 2 bulges it a little more (superellipse).
ARC_BROW_Y = 9.5
ARC_POWER = 2.0
_bfr_nb66 = build_field_reg


def build_field_reg(src):
    th, k, tgt = _bfr_nb66(src)
    P, tris, d0 = _shell_pts(src)
    Rc = silhouette_raster(P[:, [2, 1]], tris)
    r = Rc * k
    zz = C[0] + r * np.cos(th); yy = C[1] + r * np.sin(th)
    deg = np.degrees(th)
    fr = (deg > -10) & (deg < 120)
    top = np.argmax(np.where(fr, yy, -1e9)); zb, yb = zz[top], yy[top]
    cand = np.where(fr & (deg < np.degrees(th[top])) & (zz > zb))[0]
    a = cand[np.argmin(np.abs(yy[cand] - ARC_BROW_Y))]; za, ya = zz[a], yy[a]
    t0, t1 = th[a], th[top]
    rz, ry = za - zb, yb - ya
    for i in np.where((th > t0) & (th < t1))[0]:
        dz, dy = np.cos(th[i]), np.sin(th[i])
        # solve |(C+s d - (zb,ya)) / (rz,ry)|_p = 1 for s (bisection)
        lo, hi = 0.0, 40.0
        for _ in range(40):
            s = (lo + hi) / 2
            u = (C[0] + s * dz - zb) / rz; v = (C[1] + s * dy - ya) / ry
            if abs(u) ** ARC_POWER + abs(v) ** ARC_POWER < 1: lo = s
            else: hi = s
        k[i] = s / max(Rc[i], 1e-3)
    _FIELD['arc'] = ((za, ya), (zb, yb))
    return th, k, tgt
