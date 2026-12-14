"""Render a written stadium SCNE back from its own bytes (what the game will draw)."""
import sys, struct, numpy as np, matplotlib
matplotlib.use('Agg'); import matplotlib.pyplot as plt
from matplotlib.collections import PolyCollection
sys.path.insert(0, '/home/claude/tc/apf_stadium_toolchain/tools')
import apf_scene
from apf_scne_mesh_writer import expand_strip
sys.path.insert(0, '/home/claude/sfgame'); import metro_donor as MD

def load(fn):
    d = open(fn, 'rb').read()
    sc = apf_scene.parse_scene_system_part(d, outer_index=0, inner_index=0, capture_geometry=True)
    tris, mats, names = [], [], []
    for n in sc['nodes']:
        if not n.get('meshes'): continue
        P = np.array(n['meshes'][0]['_geometry']['positions']) / 100.0
        idx = struct.unpack_from(f">{n['index_count']}H", d, n['index_offset']) if n['index_count'] else ()
        for k in range(n['draw_record_count']):
            w = struct.unpack_from('>12I', d, n['draw_record_offset'] + k * 0x30)
            t = np.array([x for x in expand_strip(list(idx[w[1]:w[1] + w[2]])) if len(set(x)) == 3], int).reshape(-1, 3)
            if not len(t): continue
            T = P[t]
            ok = (T[:, :, 1] > -40).all(1)
            tris.append(T[ok]); mats += [w[8]] * int(ok.sum()); names += [n['name']] * int(ok.sum())
    return np.concatenate(tris), np.array(mats), np.array(names), d

def colours(mats, d):
    setup = MD.material_setup()
    C = np.zeros((len(mats), 3)) + 0.6
    for m, (uv, tint, g, t) in setup.items():
        hexc = MD.HEX.get(g)
        if g.startswith('seat_'):
            hexc = {'seat_blue': '#2c4a8c', 'seat_red': '#9c3330', 'seat_yellow': '#e3a226'}[g]
        c = np.array([int(hexc[i:i + 2], 16) for i in (1, 3, 5)]) / 255.0
        C[mats == m] = c
    return C

def view(T, C, eye, tgt, fov, ax, title, cull=True):
    nrm = np.cross(T[:, 1] - T[:, 0], T[:, 2] - T[:, 0]); L = np.linalg.norm(nrm, axis=1); ok = L > 1e-9
    T, C, nrm = T[ok], C[ok], nrm[ok] / L[ok, None]
    light = np.array([.35, .85, .4]); light /= np.linalg.norm(light)
    Cs = np.clip(C * (0.45 + 0.55 * np.abs(nrm @ light))[:, None], 0, 1)
    eye = np.array(eye, float); tgt = np.array(tgt, float)
    f = tgt - eye; f /= np.linalg.norm(f); r = np.cross(f, [0, 1, 0]); r /= np.linalg.norm(r); u = np.cross(r, f)
    V = T - eye; x = V @ r; y = V @ u; z = V @ f
    keep = (z > 0.5).all(1)
    if cull:     # back faces (game culls them): drawn magenta so wrong windings stand out
        front = np.einsum('ij,ij->i', nrm, eye - T.mean(1)) > 0
        T, Cs, keep_ = T[front], Cs[front], None
        V = T - eye; x = V @ r; y = V @ u; z = V @ f
        keep = (z > 0.5).all(1)
    s = 1 / np.tan(np.radians(fov) / 2)
    X = x[keep] / z[keep] * s; Y = y[keep] / z[keep] * s; D = z[keep].mean(1)
    o = np.argsort(-D)
    ax.add_collection(PolyCollection(np.stack([X, Y], -1)[o], facecolors=Cs[keep][o], edgecolors='none', antialiased=False))
    ax.set_xlim(-1.6, 1.6); ax.set_ylim(-1, 1); ax.set_aspect('equal'); ax.axis('off'); ax.set_title(title)

if __name__ == '__main__':
    fn, out = sys.argv[1], sys.argv[2]
    T, M, N, d = load(fn)
    C = colours(M, d)
    fld = np.array([[[-26.2, 0, -56.7], [26.2, 0, 56.7], [26.2, 0, -56.7]], [[-26.2, 0, -56.7], [-26.2, 0, 56.7], [26.2, 0, 56.7]]])
    T = np.concatenate([T, fld]); C = np.concatenate([C, [[0.2, 0.5, 0.2]] * 2])
    fig, axs = plt.subplots(2, 2, figsize=(20, 12.5))
    view(T, C, [230, 200, -260], [0, 0, 0], 50, axs[0, 0], 'Aerial (back faces culled, as in the game)')
    view(T, C, [0, 3, -45], [0, 14, 100], 85, axs[0, 1], 'From the south end zone, looking north')
    view(T, C, [-20, 2, 0], [60, 14, 0], 85, axs[1, 0], 'From the field, looking at the west stand')
    view(T, C, [10, 3, 30], [-30, 12, -110], 85, axs[1, 1], 'From the field, looking at the south curve')
    plt.tight_layout(); plt.savefig(out, dpi=70, facecolor='#dfe6ee')
    print('triangles drawn', len(T))
