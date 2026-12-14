"""NB38 likeness pass 2: per-head point warps applied to every vertex (eye pieces moved rigidly), landmarks pushed
through the same warp so the photo projection lines up."""
import sys, struct
import numpy as np
sys.path[:0] = ['.', 'player_tools', '../tc/apf_stadium_toolchain/tools']
import head_likeness as HL, apf_scene
from apf_scne_mesh_writer import bounding_sphere
sm = HL._sm


def load(d):
    sc = apf_scene.parse_scene_system_part(d, outer_index=0, inner_index=0)
    n = [x for x in sc['nodes'] if x['meshes']][0]; m = n['meshes'][0]; V = m['vertex_count']; st = m['streams'][0]
    C = np.array(m['position']['center']); S = np.array(m['position']['scale'])
    P = np.frombuffer(d, '>i2', V * 4, st['start']).reshape(-1, 4)[:, :3].astype(float) / 32767 * S + C
    dr = [struct.unpack_from('>12I', d, n['draw_record_offset'] + k * 0x30) for k in range(n['draw_record_count'])]
    return n, st, C, S, P, dr


def write(d, Q):
    n, st, C, S, P, dr = load(d); out = bytearray(d)
    q = np.round((Q - C) / S * 32767); assert np.abs(q).max() <= 32767
    for i in range(len(P)):
        struct.pack_into('>3h', out, st['start'] + i * 8, *map(int, q[i]))
    c_, r_ = bounding_sphere(Q)
    struct.pack_into('>f', out, n['offset'] + 0x10, float(r_)); struct.pack_into('>3f', out, n['offset'] + 0x30, *c_)
    return bytes(out)


def neck_w(y):
    return sm((y - 1.5) / 3.5)


def scale_pts(P, sx=1.04, sy=1.04, sz=1.04, pivot=(0.0, 11.0, 1.5)):
    w = neck_w(P[:, 1])[:, None]; piv = np.array(pivot)
    return P + ((piv + (P - piv) * np.array([sx, sy, sz])) - P) * w


def stretch_y(P, s, y0=2.0):
    w = neck_w(P[:, 1]); Q = P.copy(); Q[:, 1] = P[:, 1] + (y0 + (P[:, 1] - y0) * s - P[:, 1]) * w
    return Q


def widen_features(P, k=0.12, y_rng=(6.0, 18.5), x_core=4.0, x_out=7.5):
    x, y, z = P.T; ax = np.abs(x)
    g = sm((x_out - ax) / (x_out - x_core))
    wy = sm((y - y_rng[0]) / 1.5) * sm((y_rng[1] - y) / 1.5); wz = sm((z - 7.0) / 3.0)
    Q = P.copy(); Q[:, 0] = x * (1 + k * g * wy * wz)
    return Q


def apply(d, f, rigid_draws=()):
    """f: (N,3)->(N,3).  rigid_draws: draw indices moved by the warp of their centroid (eyeballs)."""
    n, st, C, S, P, dr = load(d)
    Q = f(P)
    for k in rigid_draws:
        a, c = dr[k][5], dr[k][6]
        cen = P[a:a + c].mean(0, keepdims=True); Q[a:a + c] = P[a:a + c] + (f(cen) - cen)
    return write(d, Q), P, Q
