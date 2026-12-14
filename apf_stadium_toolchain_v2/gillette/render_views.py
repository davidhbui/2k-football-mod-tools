"""Perspective check renders (z-buffer, flat colours, simple sun shading) from photo-like viewpoints.
Uses ../ext/raster2.c (compiled to /tmp/gs/bin/libraster2.so).  No game art."""
import ctypes, sys, os
from pathlib import Path
import numpy as np
from PIL import Image, ImageDraw
HERE = Path(__file__).resolve().parent
LIB = '/tmp/gs/bin/libraster2.so'
if not os.path.exists(LIB):
    os.makedirs('/tmp/gs/bin', exist_ok=True)
    os.system(f'gcc -O2 -shared -fPIC -o {LIB} {HERE.parent / "ext" / "raster2.c"}')
lib = ctypes.CDLL(LIB)
lib.render.argtypes = [ctypes.c_int, ctypes.c_void_p, ctypes.c_int, ctypes.c_int] + [ctypes.c_void_p] * 4

# (name, eye, look-at) in model metres: +z north, +x west, y up
VIEWS = [
    ('north end from the field (photo 1)', (5, 2.0, 20), (0, 25, 100)),
    ('south end from the field (photo 2)', (-5, 2.0, -10), (0, 22, -95)),
    ('upper corner overview (photo 3)', (-70, 48, -95), (0, 5, 30)),
    ('across from the east upper deck (photo 4)', (-88, 40, 0), (40, 12, 0)),
    ('aerial (photo 5)', (-160, 170, -230), (0, 0, 0)),
]


def hexc(h):
    return np.array([int(h[i:i + 2], 16) for i in (1, 3, 5)], float)


def render(tris, cols, eye, at, W=720, H=420, fovx=70.0):
    eye = np.asarray(eye, float); at = np.asarray(at, float)
    f = at - eye; f /= np.linalg.norm(f); r = np.cross(f, [0, 1.0, 0]); r /= np.linalg.norm(r); up = np.cross(r, f)
    Q = tris - eye; z = Q @ f
    ok = (z > 0.5).all(1); idx = np.nonzero(ok)[0]
    s = 1 / np.tan(np.radians(fovx) / 2)
    x = (Q[idx] @ r) / z[idx] * s; y = (Q[idx] @ up) / z[idx] * s        # GS4d fix: +x (west) = screen left facing north (was mirrored)
    sx = (x + 1) * 0.5 * W; sy = H / 2 - y * 0.5 * W
    buf = np.ascontiguousarray(np.stack([sx, sy, 1 / z[idx]], -1).astype(np.float32).reshape(-1, 9))
    ids = np.full(W * H, -1, np.int32); zb = np.zeros(W * H, np.float32)
    b0 = np.zeros(W * H, np.float32); b1 = np.zeros(W * H, np.float32)
    lib.render(len(buf), buf.ctypes.data, W, H, ids.ctypes.data, zb.ctypes.data, b0.ctypes.data, b1.ctypes.data)
    img = np.zeros((W * H, 3)); img[:] = (196, 210, 226)
    hit = ids >= 0
    img[hit] = cols[idx[ids[hit]]]
    return Image.fromarray(img.reshape(H, W, 3).clip(0, 255).astype(np.uint8))


def shade(tris, base):
    L = np.array([0.45, 0.75, -0.48]); L /= np.linalg.norm(L)
    n = np.cross(tris[:, 1] - tris[:, 0], tris[:, 2] - tris[:, 0])
    n /= np.linalg.norm(n, axis=1, keepdims=True) + 1e-9
    return base * (0.55 + 0.45 * np.abs(n @ L))[:, None]


def field_tris():
    g = [((-26.7, 0.02, -54.9), (26.7, 0.02, -54.9), (26.7, 0.02, 54.9)), ((-26.7, 0.02, -54.9), (26.7, 0.02, 54.9), (-26.7, 0.02, 54.9))]
    s = [((-67, 0, -102), (74.6, 0, -102), (74.6, 0, 102)), ((-67, 0, -102), (74.6, 0, 102), (-67, 0, 102))]
    return np.array(g + s, float), np.array([(60, 120, 60)] * 2 + [(70, 105, 65)] * 2, float)


def sheet(tris, cols, out, title):
    ft, fc = field_tris()
    T = np.concatenate([ft, tris]); C = np.concatenate([fc, shade(tris, cols)])
    ims = [render(T, C, e, a) for _, e, a in VIEWS]
    W, H = ims[0].size
    sh = Image.new('RGB', (W * 2, H * 3 + 30), 'white')
    d = ImageDraw.Draw(sh); d.text((8, 8), title, fill='black')
    for i, (im, (nm, _, _)) in enumerate(zip(ims, VIEWS)):
        x, y = (i % 2) * W, 30 + (i // 2) * H
        sh.paste(im, (x, y)); ImageDraw.Draw(sh).text((x + 6, y + 4), nm, fill='black')
    sh.save(out)


def model_tris():
    sys.path.insert(0, str(HERE))
    import gillette_model as GM
    parts = GM.build()
    T, C = [], []
    for k, prt in parts.items():
        P, N, UV, TT = prt.arrays()
        if not len(TT):
            continue
        T.append(P[TT]); C.append(np.tile(hexc(GM.COLORS[k]), (len(TT), 1)))
    return np.concatenate(T), np.concatenate(C)


if __name__ == '__main__':
    t, c = model_tris()
    sheet(t, c, sys.argv[1] if len(sys.argv) > 1 else str(HERE / 'checks' / 'GS2_views.png'), 'GS2 model (procedural, flat colours)')


def built_tris(scne_path, edits_path, skip_mats=()):
    """Live triangles read back from a built SCNE; filled groups in model colours, kept donor nodes orange."""
    import json, struct
    sys.path[:0] = [str(HERE.parent / 'tc' / 'apf_stadium_toolchain' / 'tools'), str(HERE)]
    import apf_scene
    from apf_scne_mesh_writer import expand_strip
    import gillette_model as GM
    buf = Path(scne_path).read_bytes()
    sc = apf_scene.parse_scene_system_part(buf, outer_index=0, inner_index=0)
    E = json.loads(Path(edits_path).read_text())
    grp = {int(m): i['group'] for m, i in E['materials'].items()}
    T, C = [], []
    for n in sc['nodes']:
        if not n['meshes']:
            continue
        st = n['meshes'][0]['streams'][0]
        po = [d for d in n['vertex_declarations'] if d['indexed_semantic'] == 'POSITION0'][0]['byte_offset']
        V = n['meshes'][0]['vertex_count']
        raw = np.frombuffer(buf, np.uint8, V * st['stride'], st['start']).reshape(V, st['stride'])
        Pn = np.ascontiguousarray(raw[:, po:po + 12]).view('>f4').astype(float) / 100
        idx = struct.unpack_from(f">{n['index_count']}H", buf, n['index_offset'])
        for k in range(n['draw_record_count']):
            w = struct.unpack_from('>12I', buf, n['draw_record_offset'] + k * 0x30)
            t = np.array([x for x in expand_strip(list(idx[w[1]:w[1] + w[2]])) if len(set(x)) == 3], int).reshape(-1, 3)
            t = t[(t < V).all(1)]
            if not len(t):
                continue
            tri = Pn[t]
            tri = tri[(tri[:, :, 1] > -40).all(1)]
            if w[8] in skip_mats:
                continue
            g = grp.get(w[8])
            key = g if g in GM.COLORS else None
            col = hexc(GM.COLORS[key]) if key else np.array([255, 140, 26.0])
            T.append(tri); C.append(np.tile(col, (len(tri), 1)))
    return np.concatenate(T), np.concatenate(C)
