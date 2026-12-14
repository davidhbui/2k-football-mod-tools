import sys, struct, numpy as np
sys.path[:0] = ['/home/claude/sfgame', '/home/claude/tc/apf_stadium_toolchain/tools']
import apf_scene, metro_donor as MD
from PIL import Image, ImageDraw, ImageFont
def sprites(tag):
    d = open(f'/mnt/user-data/outputs/sf/game/{tag}/soldier_{tag}_night.scne.bin', 'rb').read()
    sc = apf_scene.parse_scene_system_part(d, outer_index=0, inner_index=0, capture_geometry=True)
    n = [n for n in sc['nodes'] if n['name'] == MD.GLOW_NODE][0]
    st = n['meshes'][0]['streams'][0]; po = {x['indexed_semantic']: x['byte_offset'] for x in n['vertex_declarations']}['POSITION0']
    S = []
    for k in range(n['meshes'][0]['vertex_count'] // 4):
        P = np.array([struct.unpack_from('>3f', d, st['start'] + (4 * k + q) * st['stride'] + po) for q in range(4)])
        if np.ptp(P, 0).max() > 1: S.append(P)
    return S
def panel(tag, title):
    S = sprites(tag)
    C = np.array([P.mean(0) for P in S])
    big = [i for i, P in enumerate(S) if np.linalg.norm(P[0] - P[1]) > 300]      # tower sprites
    # the tower cluster nearest the south-east
    i0 = max(big, key=lambda i: -C[i][2] + C[i][0] * 0.01)
    cl = [i for i in big if np.linalg.norm(C[i] - C[i0]) < 1500]
    P0 = S[cl[0]]; r = (P0[0] - P0[1]); r /= np.linalg.norm(r); u = (P0[2] - P0[0]); u /= np.linalg.norm(u)
    c0 = C[cl].mean(0)
    W, H, s = 600, 420, 0.8   # px per cm
    acc = np.zeros((H, W, 3))
    yy, xx = np.mgrid[0:H, 0:W]
    for i in cl:
        P = S[i]; c = C[i] - c0; half = np.linalg.norm(P[0] - P[1]) / 2
        px, py = W / 2 + (c @ r) * s, H / 2 - (c @ u) * s
        rr = half * s
        dd = np.hypot(xx - px, yy - py) / rr
        g = np.clip(1 - dd, 0, 1) ** 2 * 0.35 + np.exp(-(dd / 0.22) ** 2) * 0.9
        acc += g[..., None] * np.array([0.55, 0.65, 1.0]) * 0.8
    hw, hh = 240 * s, 92 * s
    img = (np.clip(acc, 0, 1) * 255 + np.array([20, 30, 60]) * (1 - np.clip(acc, 0, 1))).astype(np.uint8)
    im = Image.fromarray(img); d = ImageDraw.Draw(im)
    d.rectangle([W / 2 - hw, H / 2 - hh, W / 2 + hw, H / 2 + hh], outline=(90, 90, 90))
    d.text((10, 10), f'{title}: {len(cl)} sprites, half {round(half)} cm', fill=(255, 255, 255))
    return im
a, b = panel('sf67', 'SF67'), panel('sf68', 'SF68')
o = Image.new('RGB', (1200, 420)); o.paste(a, (0, 0)); o.paste(b, (600, 0))
o.save('/mnt/user-data/outputs/sf/game/sf68/SF68 tower glow check.png'); print('ok')
