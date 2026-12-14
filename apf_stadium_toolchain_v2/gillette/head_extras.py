"""HX1 (user 2026-10-27): hair showing under the back of the helmet + a mouthguard, per player, built from the
player head's own HAIR CAP draw (hi_head draw 2: ~140 vertices on the head bone only, hidden under the helmet in game).
The cap's vertices/triangles are rewritten (same vertex count, same index count - unused indices pad as degenerates)
into:  N_LOCKS dreadlock-style locks (3-sided strands) rooted inside the helmet at the back of the skull, hanging a few cm
below the helmet's back rim, clear of the neck;  and a curved mouthguard just in front of the lips.
Every new vertex takes the cap's own skin weights (head bone), so everything moves rigidly with the head.
Colours come from the head's face texture: the locks sample its painted hair band; the mouthguard samples a small patch
painted into a corner of that band that only the cap used.  Head frame: y up (mouth line ~8 cm), z forward."""
import struct, numpy as np
import shoulder_reshape as SR
from apf_scne_mesh_writer import expand_strip, RESTART

N_LOCKS = 7
LOCK_R = 0.55          # strand radius cm
LOCK_TIP_Y = -0.5      # how low the locks reach (head frame); helmet back rim is ~3.5-4
LOCK_ROOT_Y = 8.5
GUARD_W, GUARD_H, GUARD_T, GUARD_GAP = 2.4, 0.9, 0.5, 0.35   # half-width, half-height, thickness, gap in front of lips
GUARD_UV = (0.90, 0.015, 0.98, 0.05)      # u0, v0, u1, v1 of the white patch painted into the face texture
HAIR_UV = (0.30, 0.04, 0.70, 0.12)        # region of the painted hair band the locks sample
HAIR_DRAW = 2


def _surface(P, dr, draws):
    return np.concatenate([P[dr[k][5]:dr[k][5] + dr[k][6]] for k in draws])


def geometry(P, dr):
    """-> list of pieces: (verts Nx3, uv Nx2, strips [list of index lists, local])"""
    face = _surface(P, dr, (0, 1)); pieces = []
    # ---- mouthguard: rings along x, each ring a rectangle (top-front, bottom-front, bottom-back, top-back)
    xs = np.linspace(-GUARD_W, GUARD_W, 9); yc = 8.3; ring = []
    for x in xs:
        near = face[(np.abs(face[:, 0] - x) < 0.6) & (np.abs(face[:, 1] - yc) < GUARD_H + 0.3)]
        zf = float(near[:, 2].max()) + GUARD_GAP if len(near) else 15.6 - 0.15 * x * x
        ring += [(x, yc + GUARD_H, zf), (x, yc - GUARD_H, zf), (x, yc - GUARD_H, zf - GUARD_T), (x, yc + GUARD_H, zf - GUARD_T)]
    gv = np.array(ring); n = len(xs)
    gu0, gv0, gu1, gv1 = GUARD_UV
    guv = np.array([(gu0 + (gu1 - gu0) * (i // 4) / (n - 1), gv0 + (gv1 - gv0) * ((i % 4) in (1, 2))) for i in range(len(gv))])
    strips = []
    for a, b in ((0, 1), (1, 2), (2, 3), (3, 0)):            # 4 sides, each a strip along x (outward winding fixed later)
        s = []
        for i in range(n): s += [i * 4 + a, i * 4 + b]
        strips.append(s)
    strips.append([0, 1, 3, 2]); strips.append([(n - 1) * 4 + 0, (n - 1) * 4 + 1, (n - 1) * 4 + 3, (n - 1) * 4 + 2])   # end caps (pairs)
    pieces.append((gv, guv, strips, np.array([0.0, yc, 15.0])))
    # ---- locks: 3-sided strands from inside the helmet at the back of the skull, down and slightly out
    back = lambda y, x: float(face[(np.abs(face[:, 1] - y) < 0.8) & (np.abs(face[:, 0] - x) < 1.2)][:, 2].min()) \
        if ((np.abs(face[:, 1] - y) < 0.8) & (np.abs(face[:, 0] - x) < 1.2)).any() else -4.0
    for li, x0 in enumerate(np.linspace(-5.0, 5.0, N_LOCKS)):
        rings = 4; vs = []
        for j in range(rings):
            f = j / (rings - 1); y = LOCK_ROOT_Y + (LOCK_TIP_Y - LOCK_ROOT_Y) * f
            zb = min(back(max(y, 2.0), x0), -3.0) - 1.0 - 1.4 * f        # outside the skull/neck, flaring back a little
            x = x0 * (1 + 0.12 * f) + 0.25 * np.sin(li * 1.7 + j)          # slight splay + wobble
            r = LOCK_R * (1 - 0.35 * f)
            for k in range(3):
                a = 2 * np.pi * k / 3 + li
                vs.append((x + r * np.cos(a), y, zb + r * np.sin(a)))
        vs = np.array(vs); hu0, hv0, hu1, hv1 = HAIR_UV
        uv = np.array([(hu0 + (hu1 - hu0) * ((li + (i % 3) / 3) / N_LOCKS), hv0 + (hv1 - hv0) * (i // 3) / (rings - 1)) for i in range(len(vs))])
        strips = []
        for a, b in ((0, 1), (1, 2), (2, 0)):
            s = []
            for j in range(rings): s += [j * 3 + a, j * 3 + b]
            strips.append(s)
        pieces.append((vs, uv, strips, None))
    return pieces


def apply(d):
    n, m, s0, C, S, P, dr, idx = SR._mesh(d); V = m['vertex_count']; s1 = m['streams'][1]
    out = bytearray(d); pos = np.frombuffer(bytes(out), np.uint8, V * 8, s0['start']).reshape(V, 8).copy()
    st = np.frombuffer(bytes(out), np.uint8, V * 24, s1['start']).reshape(V, 24).copy()
    k = HAIR_DRAW; v0, nv, i0, ni = dr[k][5], dr[k][6], dr[k][1], dr[k][2]
    wts = st[v0, 16:24].copy()
    pieces = geometry(P, dr)
    allv, alluv, strips = [], [], []
    for vs, uv, ss, inside in pieces:
        base = len(allv); allv += list(vs); alluv += list(uv)
        for s_ in ss:                                  # a ladder of vertex pairs; swapping every pair flips the strip
            a, b, c = (np.array(vs[t]) for t in s_[:3]); nrm = np.cross(b - a, c - a); mid = (a + b + c) / 3
            r0_ = (s_[0] // 3) * 3
            ref = inside if inside is not None else vs[r0_:r0_ + 3].mean(0) * 0.5 + vs[(s_[2] // 3) * 3:(s_[2] // 3) * 3 + 3].mean(0) * 0.5   # this side's own ring centres
            if inside is not None and len(s_) == 4 and s_ in (ss[-1], ss[-2]):          # guard end caps: face along -x / +x
                out_dir = np.array([np.sign(mid[0]), 0, 0])
            else:
                out_dir = mid - ref
                if inside is not None: out_dir = mid - np.array([mid[0], ref[1], ref[2] - 3.0])   # guard: away from its centre line
            if nrm @ out_dir < 0:
                s_ = [x for k in range(0, len(s_), 2) for x in (s_[k + 1], s_[k])]
            strips.append([base + t for t in s_])
    allv = np.array(allv); alluv = np.array(alluv)
    assert len(allv) <= nv, (len(allv), nv)
    seq = []
    for s in strips:
        if seq: seq.append(RESTART)
        seq += [v0 + t for t in s]
    assert len(seq) <= ni, (len(seq), ni)
    seq += [seq[-1]] * (ni - len(seq))
    struct.pack_into(f'>{ni}H', out, n['index_offset'] + i0 * 2, *seq)
    # normals from the final triangles
    tris = [t for t in expand_strip(seq) if len(set(t)) == 3]
    N = np.zeros((len(allv), 3))
    for a, b, c in tris:
        a, b, c = a - v0, b - v0, c - v0; fn = np.cross(allv[b] - allv[a], allv[c] - allv[a])
        for q in (a, b, c): N[q] += fn
    N /= np.linalg.norm(N, axis=1, keepdims=True) + 1e-12
    for i in range(nv):
        j = min(i, len(allv) - 1)                                   # unused vertices park on the last real one
        p = allv[j]; q = np.clip(np.round((p - C) / S * 32767), -32767, 32767)
        struct.pack_into('>3h', pos[v0 + i], 0, *map(int, q))
        nn = N[j]; tg = np.cross(nn, [0, 1, 0]); tg = tg / (np.linalg.norm(tg) + 1e-9) if np.linalg.norm(tg) > 1e-6 else np.array([1.0, 0, 0])
        struct.pack_into('>3h', st[v0 + i], 0, *map(int, np.round(nn * 32767)))
        struct.pack_into('>3h', st[v0 + i], 8, *map(int, np.round(tg * 32767)))
        struct.pack_into('>h', st[v0 + i], 6, int(round(alluv[j][0] * 16384))); struct.pack_into('>h', st[v0 + i], 14, int(round(alluv[j][1] * 16384)))
        st[v0 + i, 16:24] = wts
    out[s0['start']:s0['start'] + V * 8] = pos.tobytes(); out[s1['start']:s1['start'] + V * 24] = st.tobytes()
    return bytes(out), {'verts': f'{len(allv)}/{nv}', 'indices': f'{len([x for x in seq])}/{ni}', 'tris': len(tris)}


def paint_guard_patch(img, colour=(235, 235, 230)):
    """white patch for the mouthguard in the face texture's hair band corner (only the hair cap sampled it)."""
    from PIL import ImageDraw
    W, H = img.size; u0, v0, u1, v1 = GUARD_UV; img = img.copy()
    ImageDraw.Draw(img).rectangle((int(u0 * W) - 4, int(v0 * H) - 4, int(u1 * W) + 4, int(v1 * H) + 4), fill=colour + (255,))
    return img
