#!/usr/bin/env python3
"""NB16: modern, straight-across shoulder pads for the player models (global.iff 'player' / 'player_lo').

Instead of adding bumps / drops, the stock top-of-shoulder line is MEASURED from the model's own torso (back and
front separately) and every column of the upper body is remapped so that line becomes the target: flat at H from
the neck out to the shoulder edge, then the stock fall-off over the arm.  Every vertex in a column (jersey, pads,
sleeve tops, collar, number plate...) uses the same mapping, so the layers keep their order (no poke-through).
The collar ring drops rigidly with the back; the back-of-neck skin piece (and the low model's built-in head neck)
stretch down from a fixed top so the neck stays attached.  Shoulders are also pulled in (SLIM)."""
from __future__ import annotations
import struct
import numpy as np
import apf_scene  # noqa

H_BACK = 55.0        # target height of the back / shoulder line (stock: collar 59, pad caps ~57)
H_FRONT = 55.5
Y0 = 38.0            # below this nothing moves vertically
NECK_TOP = 65.5      # neck pieces above this stay put (head attachment)
SLIM = 0.08


def _mesh(d):
    sc = apf_scene.parse_scene_system_part(d, outer_index=0, inner_index=0)
    n = [x for x in sc['nodes'] if x['meshes']][0]; m = n['meshes'][0]; s0 = m['streams'][0]
    C = np.array(m['position']['center']); S = np.array(m['position']['scale'])
    P = np.frombuffer(d, '>i2', m['vertex_count'] * 4, s0['start']).reshape(-1, 4)[:, :3] / 32767 * S + C
    dr = [struct.unpack_from('>12I', d, n['draw_record_offset'] + k * 0x30) for k in range(n['draw_record_count'])]
    idx = struct.unpack_from(f">{n['index_count']}H", d, n['index_offset'])
    return n, m, s0, C, S, P, dr, idx


def _roles(P, dr):
    """torso / collar / neck-skin / head draws, by shape (hi and lo models order them differently)."""
    r = {}
    for k, w in enumerate(dr[:8]):
        Q = P[w[5]:w[5] + w[6]]
        if len(Q) == 0:
            continue
        lo, hi = Q.min(0), Q.max(0)
        if hi[0] > 33 and lo[1] < 5 and 58 < hi[1] < 60.5:
            r['torso'] = k
        elif hi[1] > 70:
            r['head'] = k                                   # low model only
        elif 62 < hi[1] < 64 and hi[0] > 9.5 and lo[1] > 45:
            r['collar'] = k
        elif w[6] < 60 and lo[1] > 54 and hi[1] > 65 and hi[2] < 0:
            r['stub'] = k
    return r


def _profiles(P, dr, idx, torso):
    from apf_scne_mesh_writer import expand_strip
    w = dr[torso]
    t = np.array([x for x in expand_strip(list(idx[w[1]:w[1] + w[2]])) if len(set(x)) == 3]).reshape(-1, 3)
    t = t[(t < len(P)).all(1)]
    A, B, Cc = P[t[:, 0]], P[t[:, 1]], P[t[:, 2]]
    pts = []
    for a in np.linspace(0, 1, 9):
        for b in np.linspace(0, 1 - a, max(2, int(9 * (1 - a)))):
            pts.append(A + (B - A) * a + (Cc - A) * b)
    Q = np.concatenate(pts)
    xs = np.arange(0, 40.01, 0.5)
    prof = {}
    for side, sel in (('b', Q[:, 2] < -1.0), ('f', Q[:, 2] > 1.0)):
        R = Q[sel]; ax = np.abs(R[:, 0]); y = np.full(len(xs), np.nan)
        for i, x in enumerate(xs):
            s = np.abs(ax - x) < 0.6
            if s.any():
                y[i] = R[s, 1].max()
        ok = ~np.isnan(y); y = np.interp(xs, xs[ok], y[ok])
        y = np.convolve(np.pad(y, 2, mode='edge'), np.ones(5) / 5, mode='valid')
        prof[side] = y
    return xs, prof


def _target(xs, T0, H):
    """flat at H out to the shoulder edge, then the stock fall-off, joined with a rounded corner."""
    edge = xs[np.nonzero((T0 >= H - 0.5) & (xs <= 32))[0].max()] if np.any((T0 >= H - 0.5) & (xs <= 32)) else 26.0
    Tt = np.where(xs <= edge, H, np.minimum(T0, H))
    Tt = np.convolve(np.pad(Tt, 4, mode='edge'), np.ones(9) / 9, mode='valid')      # round the corner (~4 units)
    Tt[xs <= edge - 4] = H
    return np.minimum(Tt, T0), edge                       # only ever lowers (keeps the front V-neck)


def reshape(d, out, h_back=H_BACK, h_front=H_FRONT, slim=SLIM, report=None):
    n, m, s0, C, S, P, dr, idx = _mesh(d)
    roles = _roles(P, dr)
    xs, T0 = _profiles(P, dr, idx, roles['torso'])
    Tb, eb = _target(xs, T0['b'], h_back)
    Tf, ef = _target(xs, T0['f'], h_front)
    owner = np.full(len(P), -1)
    for k, w in enumerate(dr):
        owner[w[5]:w[5] + w[6]] = k
    x, y, z = P[:, 0], P[:, 1], P[:, 2]
    ax = np.abs(x)
    wb = np.clip((1.5 - z) / 3.0, 0, 1)
    T0v = wb * np.interp(ax, xs, T0['b']) + (1 - wb) * np.interp(ax, xs, T0['f'])
    Ttv = wb * np.interp(ax, xs, Tb) + (1 - wb) * np.interp(ax, xs, Tf)
    shift = Ttv - T0v
    f = (Ttv - Y0) / np.maximum(T0v - Y0, 1e-3)
    ny = np.where(y > Y0, Y0 + (y - Y0) * f, y)                          # column remap
    above = y > T0v + 0.3
    ny = np.where(above, y + shift, ny)                                  # things sitting on the surface ride along
    coll = owner == roles.get('collar', -9)                             # collar ring: rides rigidly (no fold)
    ny = np.where(coll, y + shift, ny)
    neckish = np.isin(owner, [roles.get('stub', -9), roles.get('head', -9)])
    fade = np.clip((NECK_TOP - y) / np.maximum(NECK_TOP - T0v, 1.0), 0, 1)
    ny = np.where(neckish & (y > Y0), y + shift * np.where(y > T0v, fade, 1.0), ny)
    # slim (x), as before: full at y >= 45, none below 30, arms move with the shoulder
    sy = np.clip((y - 30.0) / 15.0, 0, 1); sy = sy * sy * (3 - 2 * sy)
    g = np.where(ax <= 34, ax, np.where(ax <= 45, 34.0, 34.0 * np.clip((60 - ax) / 15.0, 0, 1)))
    nx = x - np.sign(x) * slim * g * sy
    nx = np.where(owner == roles.get('head', -9), x, nx)
    moved = 0
    for i in np.nonzero((np.abs(nx - x) > 1e-4) | (np.abs(ny - y) > 1e-4))[0]:
        q = np.array([nx[i], ny[i], z[i]])
        qq = np.clip(np.round((q - C) / S * 32767), -32767, 32767)
        struct.pack_into('>2h', out, s0['start'] + i * 8, int(qq[0]), int(qq[1])); moved += 1
    if report is not None:
        report.update(roles=roles, edge_back=float(eb), edge_front=float(ef), moved=moved,
                      stock_back=[round(float(v), 1) for v in T0['b'][::4]],
                      target_back=[round(float(v), 1) for v in Tb[::4]])
    return moved
