"""Pseudo game pose: rotate arm-weighted vertices (arm-only bones, by weight) down about the shoulder joint, so
bind-pose edits can be judged the way they look in game.  python3 posed.py out.png ANGLE files..."""
import sys, os, struct, numpy as np
sys.path[:0] = ['.', 'player_tools', '../tc/apf_stadium_toolchain/tools']
import shoulder_reshape as SR, render_views as R
from prender import tris, body_col
from PIL import Image
from apf_scne_mesh_writer import expand_strip
J = np.array([22.0, 45.0, -1.0])
def armfrac(d):
    """Weight with which each vertex follows the arm: arm-only bones + the humerus_twist_25 bones the jersey shares
    (torso-draw bones centred at |x| > 24, y < 46)."""
    n, m, s0, C, S, P, dr, idx = SR._mesh(d)
    V = m['vertex_count']; B = np.frombuffer(d, np.uint8, V * 24, m['streams'][1]['start']).reshape(-1, 24)[:, 16:24]
    f = SR.arm_fraction(d, P, dr)
    w = dr[SR._roles(P, dr)['torso']]; own = {}
    for i in range(w[5], w[5] + w[6]):
        for j in range(4):
            if B[i, 4 + j] > 40: own.setdefault(int(B[i, j]), []).append(i)
    hum = [b for b, v in own.items() if abs(P[v, 0].mean()) > 24 and P[v, 1].mean() < 46]
    g = np.zeros(V)
    for j in range(4):
        g += np.isin(B[:, j], hum) * B[:, 4 + j] / 255.0
    return np.clip(np.maximum(f, g), 0, 1), P
def posed_tris(d, ang):
    stock = '/tmp/gs/player_lo.scne' if len(d) < 500000 else '/tmp/gs/player.scne'
    f, _ = armfrac(open(stock, 'rb').read()); P = SR._mesh(d)[5]
    a = np.radians(ang); Q = P.copy()
    for sg in (1, -1):
        sel = (np.sign(P[:, 0]) == sg) & (f > 0)
        Jc = J * [sg, 1, 1]; rel = P[sel] - Jc
        c, s = np.cos(-sg * a), np.sin(-sg * a)
        rot = np.stack([rel[:, 0] * c - rel[:, 1] * s, rel[:, 0] * s + rel[:, 1] * c, rel[:, 2]], 1)
        Q[sel] = P[sel] + (rot - rel) * f[sel, None]
    return Q
VIEWS2 = [((0, 52, 150), (0, 48, 0), 30), ((0, 52, -150), (0, 48, 0), 30), ((0, 75, 140), (0, 48, 0), 30), ((0, 75, -140), (0, 48, 0), 30)]
if __name__ == '__main__':
    out, ang = sys.argv[1], float(sys.argv[2]); files = sys.argv[3:]
    from apf_scene import parse_scene_system_part
    ims = []
    for fn in files:
        d = open(fn, 'rb').read(); Q = posed_tris(d, ang)
        sc = parse_scene_system_part(d, outer_index=0, inner_index=0); n = [x for x in sc['nodes'] if x['meshes']][0]
        idx = struct.unpack_from(f">{n['index_count']}H", d, n['index_offset']); T = []; Cc = []
        for k in range(n['draw_record_count']):
            w = struct.unpack_from('>12I', d, n['draw_record_offset'] + k * 0x30)
            t = np.array([x for x in expand_strip(list(idx[w[1]:w[1] + w[2]])) if len(set(x)) == 3]).reshape(-1, 3); t = t[(t < len(Q)).all(1)]
            T.append(Q[t]); Cc.append(np.tile(np.array(body_col(k, w[8]), float), (len(t), 1)))
        TT = np.concatenate(T); CC = np.concatenate(Cc)
        for e, a_, fv in (VIEWS2 if __import__('os').environ.get('V2') else [((0, 55, 120), (0, 40, 0), 42), ((0, 55, -120), (0, 40, 0), 42), ((110, 50, 20), (0, 40, 0), 42), ((40, 70, 60), (25, 42, 0), 22)]):
            nn = np.cross(TT[:, 1] - TT[:, 0], TT[:, 2] - TT[:, 0]); keep = (nn * (np.asarray(e) - TT.mean(1))).sum(1) > 0
            im = np.asarray(R.render(TT[keep], R.shade(TT[keep], CC[keep]), e, a_, 330, 330, fv)).copy()
            sky = (np.abs(im.astype(int) - [196, 210, 226]).sum(-1) < 4); im[sky] = [255, 0, 255]; ims.append(Image.fromarray(im))
    c = Image.new('RGB', (330 * 4, 330 * len(files)))
    for i, im in enumerate(ims): c.paste(im, ((i % 4) * 330, (i // 4) * 330))
    c.save(out)
