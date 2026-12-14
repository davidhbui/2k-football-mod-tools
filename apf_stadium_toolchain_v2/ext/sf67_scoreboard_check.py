"""read-back: draw the built board (materials 23/24 with the built texture block, digit quads with a sample '8')"""
import sys, struct, numpy as np
sys.path[:0] = ['/home/claude/sfgame', '/home/claude/tc/apf_stadium_toolchain/tools', '/home/claude/tc/apf_stadium_toolchain']
import apf_scene, tex_patch, metro_donor as MD
from apf_scne_mesh_writer import expand_strip
from PIL import Image, ImageDraw
tag = sys.argv[1]
O = f'/mnt/user-data/outputs/sf/game/{tag}/'
d = open(O + f'soldier_{tag}_day.scne.bin', 'rb').read()
blk = open(O + f'soldier_tex_block1_{tag}.bin', 'rb').read()
tex = {t: np.asarray(tex_patch.decode(blk, MD.d0, t).convert('RGB')) for t in (19, 21)}
sc = apf_scene.parse_scene_system_part(d, outer_index=0, inner_index=0, capture_geometry=True)
n = [n for n in sc['nodes'] if n['name'] == 'jumbotronB_group_north'][0]
st = n['meshes'][0]['streams'][0]
dec = {x['indexed_semantic']: x['byte_offset'] for x in n['vertex_declarations']}
idx = struct.unpack_from(f">{n['index_count']}H", d, n['index_offset'])
def vert(v):
    o = st['start'] + v * st['stride']
    p = struct.unpack_from('>3f', d, o + dec['POSITION0'])
    uv = np.frombuffer(d[o + dec['TEXCOORD0']:o + dec['TEXCOORD0'] + 8], '>f2').astype(float)
    return np.array(p) / 100, uv[:2]
S = 40; X0, X1, Y0, Y1 = -15, 15, 19.5, 36
W, H = int((X1 - X0) * S), int((Y1 - Y0) * S)
img = np.zeros((H, W, 3), np.uint8) + 90
def px(p):
    return (X1 - p[0]) * S, (Y1 - p[1]) * S          # viewer-left = +x
glyph = Image.new('L', (50, 70), 0); gd = ImageDraw.Draw(glyph)
for j in range(7):
    for i in range(5):
        if (j in (0, 3, 6)) or i in (0, 4):
            gd.ellipse([i * 10 + 1, j * 10 + 1, i * 10 + 8, j * 10 + 8], fill=255)
glyph = np.asarray(glyph)
order = []
for k in range(n['draw_record_count']):
    w = struct.unpack_from('>12I', d, n['draw_record_offset'] + k * 0x30)
    order.append((0 if w[8] in (23, 24) else 1, k))
for _, k in sorted(order):
    w = struct.unpack_from('>12I', d, n['draw_record_offset'] + k * 0x30)
    mat = w[8]
    tris = [t for t in expand_strip(list(idx[w[1]:w[1] + w[2]])) if len(set(t)) == 3]
    for t in tris:
        V = [vert(v) for v in t]
        P = np.array([px(p) for p, _ in V]); U = np.array([uv for _, uv in V])
        e1, e2 = P[1] - P[0], P[2] - P[0]
        if abs(e1[0] * e2[1] - e1[1] * e2[0]) < 1: continue
        if V[0][0][2] < 100: continue                 # south board / other end
        x0, y0 = np.floor(P.min(0)).astype(int); x1, y1 = np.ceil(P.max(0)).astype(int)
        A = np.array([[P[1][0] - P[0][0], P[2][0] - P[0][0]], [P[1][1] - P[0][1], P[2][1] - P[0][1]]])
        Ai = np.linalg.inv(A)
        for y in range(max(y0, 0), min(y1, H)):
            for x in range(max(x0, 0), min(x1, W)):
                b = Ai @ (np.array([x + .5, y + .5]) - P[0])
                if b[0] < -1e-3 or b[1] < -1e-3 or b.sum() > 1.001: continue
                if mat in (23, 24):
                    uv = U[0] + b[0] * (U[1] - U[0]) + b[1] * (U[2] - U[0])
                    T = tex[19 if mat == 23 else 21]
                    img[y, x] = T[int(np.clip(uv[1], 0, .999) * T.shape[0]), int(np.clip(uv[0], 0, .999) * T.shape[1])]
                elif mat in MD.DIGIT_MATS:
                    gx = (x - P[:, 0].min()) / max(np.ptp(P[:, 0]), 1); gy = (y - P[:, 1].min()) / max(np.ptp(P[:, 1]), 1)
                    if glyph[int(np.clip(gy, 0, .999) * 70), int(np.clip(gx, 0, .999) * 50)] > 128:
                        img[y, x] = (250, 245, 220)
Image.fromarray(img).save(O + f'{tag.upper()} scoreboard check.png')
print('ok')
