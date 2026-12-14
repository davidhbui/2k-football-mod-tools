"""SF57 render-back: Chicago surroundings read back from the written exterior parts + the SF55 stadium on top
(the game draws the surroundings first without depth, then the stadium).  Magenta = nothing drawn (a hole)."""
import sys, struct, numpy as np
sys.path.insert(0, '/home/claude/ext'); sys.path.insert(0, '/home/claude/sfgame')
import pano, seatview
from pano import lib, apf_scene, expand_strip, extmat
from PIL import Image, ImageDraw, ImageFont
import metro_donor as MD

BG = np.array([255, 0, 255], np.float32)
OUT = '/home/claude/sfgame/out57/'


def load_ext(v):
    s0 = open(OUT + v + '.part0.bin', 'rb').read(); b1 = open(OUT + v + '.part1.bin', 'rb').read()
    sc = apf_scene.parse_scene_system_part(s0, outer_index=0, inner_index=0, capture_geometry=True)
    tex = pano.textures(s0, b1); MT = extmat.mat_tex(s0)
    tris, uvs, mats, order = [], [], [], []
    for n in sc['nodes']:
        m = n['meshes'][0]; P = np.array(m['_geometry']['positions']) / 100.0
        st = m['streams'][0]; S_ = st['stride']; V = m['vertex_count']
        raw = np.frombuffer(s0, np.uint8, V * S_, st['start']).reshape(V, S_)
        for dcl in n['vertex_declarations']:
            if dcl['indexed_semantic'] == 'TEXCOORD0':
                col = np.ascontiguousarray(raw[:, dcl['byte_offset']:dcl['byte_offset'] + 8])
                uv = col.view('>f2')[:, :2].astype(float)
        idx = struct.unpack_from(f">{n['index_count']}H", s0, n['index_offset'])
        for k in range(n['draw_record_count']):
            w = struct.unpack_from('>12I', s0, n['draw_record_offset'] + k * 0x30)
            t = np.array([x for x in expand_strip(list(idx[w[1]:w[1] + w[2]])) if len(set(x)) == 3], int).reshape(-1, 3)
            tris.append(P[t]); uvs.append(uv[t]); mats += [w[8]] * len(t)
    tex_of = {m: (sorted(vv, key=lambda x: x[1])[0][0] if vv else None) for m, vv in MT.items()}
    T = np.concatenate(tris); UV = np.concatenate(uvs); M = np.array(mats)
    # preview only: split big triangles (the ground ring) so the simple rasteriser's near-plane cull does not drop them
    for _ in range(4):
        big = np.ptp(T[:, :, [0, 2]], axis=1).max(1) > 60
        if not big.any():
            break
        Tb, Ub = T[big], UV[big]
        m = lambda A, i, j: (A[:, i] + A[:, j]) / 2
        nt = [];  nu = []
        for A, out in ((Tb, nt), (Ub, nu)):
            a, b, c = A[:, 0], A[:, 1], A[:, 2]; ab, bc, ca = m(A, 0, 1), m(A, 1, 2), m(A, 2, 0)
            out += [np.stack(x, 1) for x in ((a, ab, ca), (ab, b, bc), (ca, bc, c), (ab, bc, ca))]
        # keep draw order: each big triangle's 4 children replace it in place
        keepi = np.nonzero(~big)[0]; bi = np.nonzero(big)[0]
        order = np.concatenate([keepi.astype(float), np.repeat(bi, 4) + np.tile([0, .1, .2, .3], len(bi))])
        allT = np.concatenate([T[~big]] + [np.stack([x[k] for x in nt]) for k in range(len(bi))]) if False else None
        childT = np.stack(nt, 1).reshape(-1, 3, 3); childU = np.stack(nu, 1).reshape(-1, 3, 2)
        T2 = np.concatenate([T[~big], childT]); U2 = np.concatenate([UV[~big], childU]); M2 = np.concatenate([M[~big], np.repeat(M[big], 4)])
        o = np.argsort(order, kind='stable'); T, UV, M = T2[o], U2[o], M2[o]
    return T, UV, M, tex, tex_of, np.arange(len(T))


def raster(T, eye, at, W, H, fovx):
    f = at - eye; f = f / np.linalg.norm(f); r = np.cross(f, [0, 1.0, 0]); r /= np.linalg.norm(r); up = np.cross(r, f)
    Q = T - eye; z = Q @ f; ok = (z > 0.3).all(1); idx = np.nonzero(ok)[0]; s = 1 / np.tan(np.radians(fovx) / 2)
    x = (Q[idx] @ r) / z[idx] * s; y = (Q[idx] @ up) / z[idx] * s
    sx = (x + 1) * 0.5 * W; sy = H / 2 - y * 0.5 * W
    return idx, np.stack([sx, sy, 1 / z[idx]], -1).astype(np.float32)


def painter(E, eye, at, W, H, fovx):
    """exterior in draw order (later triangles win), like the game (no depth test)."""
    T, UV, M, tex, tex_of, _ = E
    idx, s = raster(T, eye, at, W, H, fovx)
    # fake depth = draw order (perspective-correct barycentrics need the real 1/z, so raster one draw-slice at a time)
    img = np.zeros((W * H, 3), np.float32); img[:] = BG
    step = 64
    for c0 in range(0, len(idx), step):
        sl = slice(c0, c0 + step)
        buf = np.ascontiguousarray(s[sl].reshape(-1, 9))
        ids = np.full(W * H, -1, np.int32); zb = np.zeros(W * H, np.float32)
        b0 = np.zeros(W * H, np.float32); b1 = np.zeros(W * H, np.float32)
        lib.render(len(buf), buf.ctypes.data, W, H, ids.ctypes.data, zb.ctypes.data, b0.ctypes.data, b1.ctypes.data)
        hit = ids >= 0
        if not hit.any():
            continue
        ti = idx[sl][ids[hit]]; l0 = b0[hit]; l1 = b1[hit]; l2 = 1 - l0 - l1
        uv = UV[ti, 0] * l0[:, None] + UV[ti, 1] * l1[:, None] + UV[ti, 2] * l2[:, None]
        cur = img[hit]
        for m in np.unique(M[ti]):
            sel = M[ti] == m; im = tex[tex_of[int(m)]]; h, w = im.shape[:2]
            u = np.clip(uv[sel, 0], 0, 1) * (w - 1); v = np.clip(uv[sel, 1], 0, 1) * (h - 1)
            px = im[v.astype(int), u.astype(int)]; a = px[:, 3:4] >= 128
            cur[sel] = np.where(a, px[:, :3], cur[sel])
        img[hit] = cur
    return img


def stadium(D, eye, at, W, H, fovx):
    T, UV, M, tex, tex_of, tint = D
    idx, s = raster(T, eye, at, W, H, fovx)
    buf = np.ascontiguousarray(s.reshape(-1, 9))
    ids = np.full(W * H, -1, np.int32); zb = np.zeros(W * H, np.float32); b0 = np.zeros(W * H, np.float32); b1 = np.zeros(W * H, np.float32)
    lib.render(len(buf), buf.ctypes.data, W, H, ids.ctypes.data, zb.ctypes.data, b0.ctypes.data, b1.ctypes.data)
    out = np.zeros((W * H, 3), np.float32); hit = ids >= 0
    ti = idx[ids[hit]]; l0 = b0[hit]; l1 = b1[hit]; l2 = 1 - l0 - l1
    uv = UV[ti, 0] * l0[:, None] + UV[ti, 1] * l1[:, None] + UV[ti, 2] * l2[:, None]
    col = np.full((len(ti), 3), 128.0)
    for m in np.unique(M[ti]):
        sel = M[ti] == m; t_ = tex_of.get(int(m)); tn = tint.get(int(m), np.ones(3) * .4)
        if t_ is None or t_ not in tex:
            continue
        im = tex[t_]; h, w = im.shape[:2]
        u = np.mod(uv[sel, 0], 1.0) * (w - 1); v = np.mod(uv[sel, 1], 1.0) * (h - 1)
        px = im[v.astype(int), u.astype(int)]
        col[sel] = np.clip(px[:, :3] * tn / 0.4, 0, 255)
    out[hit] = col
    return out, hit


def shot(E, D, eye, at, W=640, H=360, fovx=70):
    eye = np.array(eye, float); at = np.array(at, float)
    img = painter(E, eye, at, W, H, fovx)
    if D is not None:
        s, hit = stadium(D, eye, at, W, H, fovx)
        img[hit] = s[hit]
    return img.reshape(H, W, 3).astype(np.uint8)


if __name__ == '__main__':
    MD.BLOCK1 = '/mnt/user-data/outputs/sf/game/sf55/soldier_tex_block1_sf55.bin'
    D = seatview.load('/mnt/user-data/outputs/sf/game/sf55/soldier_sf55_day.scne.bin')
    D = (D[0], D[1], D[2], D[3], D[4], D[5])
    keep = D[2] != 1                      # glow sprites off
    D = (D[0][keep], D[1][keep], D[2][keep], D[3], D[4], D[5])
    # model frame: +x west, +z north
    views = [('north from the south stands', (0, 30, -95), (0, 20, 300)),
             ('east (lake) from the west stands', (45, 28, 0), (-300, 10, 0)),
             ('west from the east stands', (-45, 28, 0), (300, 10, 0)),
             ('south from the north end', (0, 25, 80), (0, 10, -300)),
             ('blimp, NE', (-260, 230, 300), (0, 0, 0)),
             ('blimp, SW', (260, 200, -300), (0, 0, 0)),
             ('straight down', (0, 900, -0.01), (0, 0, 0)),
             ('south-east low', (-140, 40, -200), (0, 10, 0))]
    font = ImageFont.truetype('/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf', 16)
    for v in sys.argv[1:] or ['dry']:
        E = load_ext(v)
        tiles = []
        for label, eye, at in views:
            im = Image.fromarray(shot(E, D, eye, at)); ImageDraw.Draw(im).text((8, 6), f'{v}: {label}', fill=(255, 255, 0), font=font)
            tiles.append(im)
        sheet = Image.new('RGB', (1280, 360 * 4))
        for k, im in enumerate(tiles):
            sheet.paste(im, ((k % 2) * 640, (k // 2) * 360))
        sheet.save(f'/tmp/claude-0/-home-claude/89055754-66ea-552f-a779-65fac8ae972b/scratchpad/sf57_{v}.png')
        print('ok', v)
