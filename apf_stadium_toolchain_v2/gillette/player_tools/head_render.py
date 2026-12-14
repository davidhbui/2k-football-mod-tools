"""Textured head render: python3 head_render.py out.png id [id ...]  (front + 3/4 views per head, label)."""
import sys, struct, numpy as np
sys.path[:0] = ['.', '../tc/apf_stadium_toolchain/tools']
import apf_scene
from apf_scne_mesh_writer import expand_strip
from PIL import Image, ImageDraw
def load(hid):
    D = f'/tmp/gs/heads/{hid}/'
    d = open(D + 'hi_head.scne', 'rb').read()
    sc = apf_scene.parse_scene_system_part(d, outer_index=0, inner_index=0)
    n = [x for x in sc['nodes'] if x['meshes']][0]; m = n['meshes'][0]; V = m['vertex_count']
    P = np.frombuffer(d, '>i2', V * 4, m['streams'][0]['start']).reshape(-1, 4)[:, :3] / 32767 * np.array(m['position']['scale']) + np.array(m['position']['center'])
    S1 = np.frombuffer(d, '>i2', V * 12, m['streams'][1]['start']).reshape(-1, 12); UV = np.stack([S1[:, 3], S1[:, 7]], 1) / 16384
    idx = struct.unpack_from(f">{n['index_count']}H", d, n['index_offset'])
    tex = {k: np.asarray(Image.open(D + f'{k}.png').convert('RGB'), float) for k in ('face', 'hair') if __import__('os').path.exists(D + f'{k}.png')}
    draws = []
    for k in range(n['draw_record_count']):
        w = struct.unpack_from('>12I', d, n['draw_record_offset'] + k * 0x30)
        t = np.array([x for x in expand_strip(list(idx[w[1]:w[1] + w[2]])) if len(set(x)) == 3]).reshape(-1, 3); t = t[(t < V).all(1)]
        draws.append((k, w[8], t))
    return P, UV, draws, tex
def render(P, UV, draws, tex, yaw, W=300, H=360, texmap=None):
    a = np.radians(yaw); R = np.array([[np.cos(a), 0, np.sin(a)], [0, 1, 0], [-np.sin(a), 0, np.cos(a)]])
    Q = (P - P.mean(0)) @ R.T
    s = H * 0.85 / (np.ptp(P[:, 1]) + 1e-6)
    sx = Q[:, 0] * s + W / 2; sy = -Q[:, 1] * s + H / 2; z = Q[:, 2]
    img = np.full((H, W, 3), 235.0); zb = np.full((H, W), -1e9)
    L = np.array([0.3, 0.4, 1.0]); L /= np.linalg.norm(L)
    for k, mat, t in draws:
        tx = (texmap or {}).get(k)
        T = tex.get(tx) if tx else None
        for tri in t:
            xs, ys = sx[tri], sy[tri]
            x0, x1 = int(max(0, xs.min())), int(min(W - 1, xs.max()) + 1); y0, y1 = int(max(0, ys.min())), int(min(H - 1, ys.max()) + 1)
            if x1 <= x0 or y1 <= y0: continue
            A = np.array([[xs[1] - xs[0], xs[2] - xs[0]], [ys[1] - ys[0], ys[2] - ys[0]]])
            if abs(np.linalg.det(A)) < 1e-6: continue
            yy, xx = np.mgrid[y0:y1, x0:x1]; b = np.linalg.inv(A) @ np.stack([xx.ravel() - xs[0], yy.ravel() - ys[0]])
            l1, l2 = b; l0 = 1 - l1 - l2; ins = (l0 >= -1e-3) & (l1 >= -1e-3) & (l2 >= -1e-3)
            if not ins.any(): continue
            px, py = xx.ravel()[ins], yy.ravel()[ins]; dz = l0[ins] * z[tri[0]] + l1[ins] * z[tri[1]] + l2[ins] * z[tri[2]]
            nrm = np.cross(Q[tri[1]] - Q[tri[0]], Q[tri[2]] - Q[tri[0]]); nl = np.linalg.norm(nrm)
            sh = 0.55 + 0.45 * abs(nrm @ L) / nl if nl > 0 else 1
            if T is not None:
                uv = l0[ins, None] * UV[tri[0]] + l1[ins, None] * UV[tri[1]] + l2[ins, None] * UV[tri[2]]
                h_, w_ = T.shape[:2]
                c = T[np.clip((uv[:, 1] % 1) * h_, 0, h_ - 1).astype(int), np.clip((uv[:, 0] % 1) * w_, 0, w_ - 1).astype(int)]
            else:
                c = np.tile([150.0, 150, 150], (len(px), 1))
            up = dz > zb[py, px]; zb[py[up], px[up]] = dz[up]; img[py[up], px[up]] = c[up] * sh
    return Image.fromarray(img.clip(0, 255).astype(np.uint8))
TEXMAP = {0: 'face', 1: 'face', 2: 'face', 3: 'face', 4: 'hair'}
if __name__ == '__main__':
    out = sys.argv[1]; ids = sys.argv[2:]
    cols = 6; tiles = []
    for hid in ids:
        P, UV, dr, tex = load(hid)
        tm = {}
        for k, mat, t in dr:
            v = np.unique(t); y0, y1 = P[v, 1].min(), P[v, 1].max()
            if k in (0, 1, 2): tm[k] = 'face'
            elif 'hair' in tex and y0 > 16 and y1 > 22: tm[k] = 'hair'
        a = render(P, UV, dr, tex, 0, texmap=tm); b = render(P, UV, dr, tex, int(__import__('os').environ.get('ANGLE','35')), texmap=tm)
        t = Image.new('RGB', (600, 380), (255, 255, 255)); t.paste(a, (0, 0)); t.paste(b, (300, 0))
        ImageDraw.Draw(t).text((8, 362), str(hid), fill=(0, 0, 0)); tiles.append(t)
    c = Image.new('RGB', (600 * min(cols, len(tiles)), 380 * ((len(tiles) + cols - 1) // cols)), (255, 255, 255))
    for i, t in enumerate(tiles): c.paste(t, ((i % cols) * 600, (i // cols) * 380))
    c.save(out)

ANGLES=1
