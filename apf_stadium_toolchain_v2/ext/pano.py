"""Textured 360-degree previews of every exterior (surroundings) design, seen from above the field."""
import sys, struct, ctypes, numpy as np
sys.path.insert(0, '/home/claude/tc/apf_stadium_toolchain'); sys.path.insert(0, '/home/claude/tc/apf_stadium_toolchain/tools')
import apf_scene, apf_inner, extmat
from apf_scne_mesh_writer import expand_strip
from PIL import Image, ImageDraw, ImageFont
lib = ctypes.CDLL('/home/claude/ext/libraster2.so')
lib.render.argtypes = [ctypes.c_int, ctypes.c_void_p, ctypes.c_int, ctypes.c_int] + [ctypes.c_void_p] * 4
S = '/mnt/user-data/uploads/APF Stadiums/Stadium Kit/scan'

def textures(s0, b1):
    u32 = lambda o: struct.unpack_from('>I', s0, o)[0]
    n = u32(0x20); t = 0x24 + u32(0x24) - 1
    out = {}
    for i in range(n):
        raw = s0[t + i * 0xE0:t + i * 0xE0 + 0xE0]
        try:
            meta = dict(apf_inner.parse_txtr_metadata(raw))
            at = u32(t + i * 0xE0 + 0x6C) & ~0xFFF
            W, H, rgba = apf_inner.decode_txtr_base_rgba(meta, b1[at:at + meta['vc_base_data_length']])
            out[i] = np.frombuffer(rgba, np.uint8).reshape(H, W, 4).astype(np.float32)
        except Exception:
            pass
    return out

def load(o):
    s0 = open(f'{S}/exterior_{o}/exterior.SCNE.part0.bin', 'rb').read()
    b1 = open(f'{S}/exterior_{o}/exterior.SCNE.part1.bin', 'rb').read()
    sc = apf_scene.parse_scene_system_part(s0, outer_index=0, inner_index=0, capture_geometry=True)
    tex = textures(s0, b1); MT = extmat.mat_tex(s0)
    tris, uvs, mats = [], [], []
    for n in sc['nodes']:
        if not n.get('meshes'): continue
        m = n['meshes'][0]; P = np.array(m['_geometry']['positions']) / 100.0
        st = m['streams'][0]; S_ = st['stride']; V = m['vertex_count']
        raw = np.frombuffer(s0, np.uint8, V * S_, st['start']).reshape(V, S_)
        uv = np.zeros((V, 2))
        for dcl in n['vertex_declarations']:
            if dcl['indexed_semantic'] == 'TEXCOORD0':
                o_ = dcl['byte_offset']; f = dcl['format_name']
                col = np.ascontiguousarray(raw[:, o_:o_ + 8])
                if f == 'float16x4' or f == 'float16x2': uv = col.view('>f2')[:, :2].astype(float)
                elif f.startswith('float32'): uv = col.view('>f4')[:, :2].astype(float)
                elif f.startswith('snorm16'): uv = col.view('>i2')[:, :2] / 32767.0
        idx = struct.unpack_from(f">{n['index_count']}H", s0, n['index_offset']) if n['index_count'] else ()
        for k in range(n['draw_record_count']):
            w = struct.unpack_from('>12I', s0, n['draw_record_offset'] + k * 0x30)
            t = np.array([x for x in expand_strip(list(idx[w[1]:w[1] + w[2]])) if len(set(x)) == 3], int).reshape(-1, 3)
            t = t[(t < V).all(1)]
            if not len(t): continue
            tris.append(P[t]); uvs.append(uv[t]); mats += [w[8]] * len(t)
    T = np.concatenate(tris); UV = np.concatenate(uvs); M = np.array(mats)
    tex_of = {m: (sorted(v, key=lambda x: x[1])[0][0] if v else None) for m, v in MT.items()}
    return T, UV, M, tex, tex_of

def view(T, UV, M, tex, tex_of, eye, yaw, W=480, H=300, fovx=90.0):
    f = np.array([np.sin(yaw), 0, np.cos(yaw)]); up = np.array([0, 1.0, 0]); r = np.cross(f, up)
    Q = T - eye; z = Q @ f; ok = (z > 0.5).all(1)
    idx = np.nonzero(ok)[0]; s = 1 / np.tan(np.radians(fovx) / 2)
    x = (Q[idx] @ r) / z[idx] * s; y = (Q[idx] @ up) / z[idx] * s
    sx = (x + 1) * 0.5 * W; sy = H / 2 - y * 0.5 * W
    buf = np.ascontiguousarray(np.stack([sx, sy, 1 / z[idx]], -1).astype(np.float32).reshape(-1, 9))
    ids = np.full(W * H, -1, np.int32); zb = np.zeros(W * H, np.float32); b0 = np.zeros(W * H, np.float32); b1 = np.zeros(W * H, np.float32)
    lib.render(len(buf), buf.ctypes.data, W, H, ids.ctypes.data, zb.ctypes.data, b0.ctypes.data, b1.ctypes.data)
    img = np.zeros((W * H, 3), np.float32); img[:] = (205, 214, 226)
    hit = ids >= 0
    ti = idx[ids[hit]]; l0 = b0[hit]; l1 = b1[hit]; l2 = 1 - l0 - l1
    uv = UV[ti, 0] * l0[:, None] + UV[ti, 1] * l1[:, None] + UV[ti, 2] * l2[:, None]
    col = np.full((len(ti), 3), 128.0)
    for m in np.unique(M[ti]):
        sel = M[ti] == m; t_ = tex_of.get(int(m))
        if t_ is None or t_ not in tex: continue
        im = tex[t_]; h, w = im.shape[:2]
        u = np.mod(uv[sel, 0], 1.0) * (w - 1); v = np.mod(uv[sel, 1], 1.0) * (h - 1)
        px = im[v.astype(int), u.astype(int)]
        a = px[:, 3:4] / 255.0
        col[sel] = px[:, :3] * a + np.array([205, 214, 226]) * (1 - a)
    img[hit] = col
    return img.reshape(H, W, 3).astype(np.uint8)

def panorama(o):
    T, UV, M, tex, tex_of = load(o)
    eye = np.array([0.0, 25.0, 0.0])
    tiles = [view(T, UV, M, tex, tex_of, eye, np.radians(a)) for a in (0, 90, 180, 270)]
    return np.hstack(tiles), len(T)

if __name__ == '__main__':
    import json
    rows = json.load(open('/home/claude/ext/designs.json'))
    font = ImageFont.truetype('/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf', 22)
    for start in range(0, len(rows), 9):
        chunk = rows[start:start + 9]
        sheet = Image.new('RGB', (1920, len(chunk) * 336), (255, 255, 255)); d = ImageDraw.Draw(sheet)
        for k, (o, label) in enumerate(chunk):
            try:
                p, nt = panorama(o)
                sheet.paste(Image.fromarray(p), (0, k * 336 + 34))
            except Exception as e:
                nt = f'error {e}'
            d.text((8, k * 336 + 6), f'{label}   (package {o})', fill=(0, 0, 0), font=font)
        sheet.save(f'/home/claude/ext/sets_{start // 9 + 1}.png')
        print('sheet', start // 9 + 1)
