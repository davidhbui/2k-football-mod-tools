"""Textured close-ups of seat draws read back from a written SCNE (part0) + Metro's texture block."""
import sys, struct, numpy as np
sys.path.insert(0, '/home/claude/ext'); sys.path.insert(0, '/home/claude/sfgame')
import pano
from pano import lib, apf_scene, expand_strip, extmat
from PIL import Image, ImageDraw, ImageFont
import metro_donor as MD

def load(fn):
    s0 = open(fn, 'rb').read(); b1 = open(MD.BLOCK1, 'rb').read()
    sc = apf_scene.parse_scene_system_part(s0, outer_index=0, inner_index=0, capture_geometry=True)
    tex = pano.textures(s0, b1); MT = extmat.mat_tex(s0)
    tris, uvs, mats = [], [], []
    for n in sc['nodes']:
        if not n.get('meshes'): continue
        m = n['meshes'][0]; P = np.array(m['_geometry']['positions']) / 100.0
        st = m['streams'][0]; S_ = st['stride']; V = m['vertex_count']
        raw = np.frombuffer(s0, np.uint8, V * S_, st['start']).reshape(V, S_)
        uv = np.zeros((V, 2))
        for d in n['vertex_declarations']:
            if d['indexed_semantic'] == 'TEXCOORD0':
                o_ = d['byte_offset']; f = d['format_name']; col = np.ascontiguousarray(raw[:, o_:o_ + 8])
                if f.startswith('float16'): uv = col.view('>f2')[:, :2].astype(float)
                elif f.startswith('float32'): uv = col.view('>f4')[:, :2].astype(float)
        idx = struct.unpack_from(f">{n['index_count']}H", s0, n['index_offset']) if n['index_count'] else ()
        for k in range(n['draw_record_count']):
            w = struct.unpack_from('>12I', s0, n['draw_record_offset'] + k * 0x30)
            t = np.array([x for x in expand_strip(list(idx[w[1]:w[1] + w[2]])) if len(set(x)) == 3], int).reshape(-1, 3)
            t = t[(t < V).all(1)]
            if not len(t): continue
            T = P[t]; ok = (T[:, :, 1] > -40).all(1)
            tris.append(T[ok]); uvs.append(uv[t][ok]); mats += [w[8]] * int(ok.sum())
    tint = {}
    import inplace as IP
    for mm in set(mats):
        try: tint[mm] = np.array(struct.unpack_from('>3f', s0, IP.material_tint_offset(s0, mm)))
        except AssertionError: tint[mm] = np.ones(3) * 0.4
    tex_of = {m: (sorted(v, key=lambda x: x[1])[0][0] if v else None) for m, v in MT.items()}
    return np.concatenate(tris), np.concatenate(uvs), np.array(mats), tex, tex_of, tint

def view(D, eye, at, W=640, H=400, fovx=60.0):
    T, UV, M, tex, tex_of, tint = D
    f = at - eye; f /= np.linalg.norm(f); r = np.cross(f, [0, 1.0, 0]); r /= np.linalg.norm(r); up = np.cross(r, f)
    Q = T - eye; z = Q @ f; ok = (z > 0.3).all(1); idx = np.nonzero(ok)[0]; s = 1 / np.tan(np.radians(fovx) / 2)
    x = (Q[idx] @ r) / z[idx] * s; y = (Q[idx] @ up) / z[idx] * s
    sx = (x + 1) * 0.5 * W; sy = H / 2 - y * 0.5 * W
    buf = np.ascontiguousarray(np.stack([sx, sy, 1 / z[idx]], -1).astype(np.float32).reshape(-1, 9))
    ids = np.full(W * H, -1, np.int32); zb = np.zeros(W * H, np.float32); b0 = np.zeros(W * H, np.float32); b1 = np.zeros(W * H, np.float32)
    lib.render(len(buf), buf.ctypes.data, W, H, ids.ctypes.data, zb.ctypes.data, b0.ctypes.data, b1.ctypes.data)
    img = np.zeros((W * H, 3), np.float32); img[:] = (205, 214, 226)
    hit = ids >= 0; ti = idx[ids[hit]]; l0 = b0[hit]; l1 = b1[hit]; l2 = 1 - l0 - l1
    uv = UV[ti, 0] * l0[:, None] + UV[ti, 1] * l1[:, None] + UV[ti, 2] * l2[:, None]
    col = np.full((len(ti), 3), 128.0)
    for m in np.unique(M[ti]):
        sel = M[ti] == m; t_ = tex_of.get(int(m)); tn = tint.get(int(m), np.ones(3) * .4)
        if t_ is None or t_ not in tex: continue
        im = tex[t_]; h, w = im.shape[:2]
        u = np.mod(uv[sel, 0], 1.0) * (w - 1); v = np.mod(uv[sel, 1], 1.0) * (h - 1)
        px = im[v.astype(int), u.astype(int)]; a = (px[:, 3:4] >= 128)
        c = np.clip(px[:, :3] * tn / 0.4, 0, 255)          # tint ~0.4 = neutral in this preview
        col[sel] = np.where(a, c, np.array([25, 25, 28]))  # alpha-cut texels drawn dark (gap between seats)
    img[hit] = col
    return img.reshape(H, W, 3).astype(np.uint8)
