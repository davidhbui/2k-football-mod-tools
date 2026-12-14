"""T4 (user 2026-10-26): hi-model turf tape PAINTED ON from the arm skin, so it cannot be poked through when the arm
bends.  The forearm piece (wrist 8 = hi 15/33, wrist 9/10 = hi 16/34) is rebuilt as a copy of the arm skin's own
triangles over the back of the arm (ARC deg centred where the stock elbow-12 patch sits, from TAPE_ABOVE_ELBOW cm above
the elbow to the wrist): vertices are the skin's vertices (same skin weights, normals), lifted LIFT cm along the skin
normal; the triangles are runs cut from the skin's own triangle strip (joined with strip restarts), so the tape has the
skin's exact topology and bends exactly like it.  New UVs map the patch onto the piece's texture (u round the arm,
v along it).  Index count / vertex count / every other draw unchanged (unused indices pad as degenerates).
Earlier tape (T2/T3, tape_t2.py) offset a tube above the skin; the skin's sharp upper-arm/forearm weight change at the
elbow made the skin bulge through it in deep bends (bigger players worse)."""
import struct, numpy as np
import shoulder_reshape as SR
import sleeves_sl1 as SL
import tape_t2 as T2
from apf_scne_mesh_writer import RESTART

ARC = 100.0                   # T6 (T4/T5: 150)
TAPE_ABOVE_ELBOW = 7.0       # (T4)
UNDER_JERSEY = None           # T6: None -> start at the short-sleeve cut (exact copies layer by draw order: tape is drawn
START_AT_SHIRT_CUT = 7.2      #   after the shirt, so it must not overlap it).  cm below the jersey hem = shortsleeve_ss2 'hi' cut
_UNUSED_UNDER_JERSEY = 2.0            # T5: tape starts this far UP under the jersey sleeve hem (None -> use TAPE_ABOVE_ELBOW)
PALETTE_ONLY = True      # T7: only skin triangles whose bones the forearm piece has (see build())
STRAIGHTEN = False       # slide the patch's edge vertices along the skin onto straight edges (side angle / top line)
LIFT = 0.0              # T6: EXACT copy (T4/T5 lifted 0.5 mm -> depth-fighting with the skin in game). The stock
                         # long sleeve works the same way: bit-identical to the skin, drawn after it.
_OLD_LIFT = 0.05             # cm along the skin normal (bend test: worst mismatch ~= LIFT; skin can't get through)


def _strip_tris(seq):
    """(position in seq of the triangle's first index, parity, (a,b,c) as stored) for each strip triangle."""
    out = []; start = 0
    for i in range(len(seq) + 1):
        if i == len(seq) or seq[i] == RESTART:
            for k in range(start, i - 2):
                out.append((k, (k - start) % 2, (seq[k], seq[k + 1], seq[k + 2]), start))
            start = i + 1
    return out


def _raycast(o, dvec, X, T):
    """outermost hit of the ray o + s*dvec (s>0) on triangles X[T]: (point, triangle index, barycentric) or None."""
    a, b, c = X[T[:, 0]], X[T[:, 1]], X[T[:, 2]]; e1, e2 = b - a, c - a
    pv = np.cross(dvec, e2); det = (e1 * pv).sum(1); ok = np.abs(det) > 1e-9; inv = np.where(ok, 1 / np.where(ok, det, 1), 0)
    tv = o - a; u = (tv * pv).sum(1) * inv; qv = np.cross(tv, e1); v = (qv @ dvec) * inv if False else (qv * dvec).sum(1) * inv
    s_ = (e2 * qv).sum(1) * inv; hit = ok & (u >= -1e-6) & (v >= -1e-6) & (u + v <= 1 + 1e-6) & (s_ > 0)
    if not hit.any(): return None
    i = int(np.argmax(np.where(hit, s_, -1))); return o + s_[i] * dvec, i, (1 - u[i] - v[i], u[i], v[i])


def build(d, arms, arc=ARC):
    n, m, s0, C, S, P, dr, idx = SR._mesh(d); V = m['vertex_count']; s1 = m['streams'][1]
    out = bytearray(d); cen = T2._centres(d, arms); RL = SL.roles(P, dr); rep = {}
    pos = np.frombuffer(bytes(out), np.uint8, V * 8, s0['start']).reshape(V, 8).copy()
    st1 = np.frombuffer(bytes(out), np.uint8, V * 24, s1['start']).reshape(V, 24).copy()
    for sg, r in RL.items():
        arm = arms[sg]; ksk = r['skin'][0]; seq = list(idx[dr[ksk][1]:dr[ksk][1] + dr[ksk][2]])
        t, th, _ = arm.coords(P); t0, t1 = (arm.t_hem - UNDER_JERSEY if UNDER_JERSEY is not None else arm.t_hem + START_AT_SHIRT_CUT if START_AT_SHIRT_CUT is not None else arm.t_elbow - TAPE_ABOVE_ELBOW), arm.t_wrist + 0.5
        tris = _strip_tris(seq)
        shirt_keep = None
        if UNDER_JERSEY is None and START_AT_SHIRT_CUT is not None:
            # the short sleeve (shortsleeve_ss2) keeps the stock sleeve's triangles wholly above its cut; the sleeve's
            # triangles are exactly the skin's, so the tape takes every skin triangle the shirt does not keep
            import shortsleeve_ss2 as SS
            cut = arm.t_hem + SS.CUT_BELOW_HEM['hi' if V > 4000 else 'lo']; posb = np.frombuffer(d, np.uint8, V * 8, s0['start']).reshape(V, 8)
            Tsh = SL._tris(dr, idx, r['undershirt'], V); Tsh = Tsh[(t[Tsh] < cut).all(1)]
            shirt_keep = {frozenset(posb[x].tobytes() for x in tr) for tr in Tsh}
        # T7: a piece only has the bones it originally used (in game, vertices weighted to any other bone - the
        # upper-arm/elbow bones - are mis-placed and the skin shows through).  Only skin triangles whose every bone
        # is in BOTH forearm pieces' original sets are copied.
        def _bones(k_):
            x = st1[dr[k_][5]:dr[k_][5] + dr[k_][6]]; return set(x[:, 16:20][x[:, 20:24] > 0].tolist())
        allowed = _bones(r['sleeve_a']) & _bones(r['sleeve_b'])
        okv = lambda v: all(st1[v, 16 + j] in allowed for j in range(4) if st1[v, 20 + j] > 0)
        def sel(tri):
            a = np.array(tri)
            if len(set(tri)) < 3: return None                      # degenerate (strip join)
            if PALETTE_ONLY and not all(okv(v) for v in tri): return False
            tc = t[a].mean(); thc = np.angle(np.exp(1j * th[a]).mean())     # triangle centre inside the arc (solid cover;
            if shirt_keep is not None:                               # T6: start exactly where the short sleeve ends
                return bool(tc > arm.t_hem + 2.0 and tc < t1 and frozenset(posb[x].tobytes() for x in tri) not in shirt_keep
                            and abs(np.angle(np.exp(1j * (thc - cen[sg])))) < np.radians(arc / 2))
            return bool(t0 < tc < t1 and abs(np.angle(np.exp(1j * (thc - cen[sg])))) < np.radians(arc / 2))
        flags = [sel(x[2]) for x in tris]
        # maximal runs of consecutive strip triangles (same strip run) that are selected (degenerates allowed inside)
        segs = []; cur = None
        for (p, par, tri, rs), f in zip(tris, flags):
            ok = f is True or (f is None and cur is not None)
            if ok and cur is not None and cur['rs'] == rs and cur['end'] == p - 1: cur['end'] = p
            elif f is True: cur = {'rs': rs, 'beg': p, 'end': p, 'par': par}; segs.append(cur)
            else: cur = None
        for sgm in segs:                                          # trim trailing degenerates
            while len(set(seq[sgm['end']:sgm['end'] + 3])) < 3: sgm['end'] -= 1
        for role in ('sleeve_a', 'sleeve_b'):
            k = r[role]; v0, nv = dr[k][5], dr[k][6]; i0, ni = dr[k][1], dr[k][2]
            used = sorted({v for s_ in segs for v in seq[s_['beg']:s_['end'] + 3]})
            assert len(used) <= nv, (role, len(used), nv)
            loc = {v: v0 + i for i, v in enumerate(used)}
            new = []
            for s_ in segs:
                run = [loc[v] for v in seq[s_['beg']:s_['end'] + 3]]
                if s_['par']: run = [run[0]] + run                 # keep each triangle's facing (strip parity)
                if new: new.append(RESTART)
                new += run
            assert len(new) <= ni, (role, len(new), ni)
            new += [new[-1]] * (ni - len(new))                    # pad: degenerate
            # check: same oriented triangles as the skin region
            from apf_scne_mesh_writer import expand_strip
            inv = {b: a for a, b in loc.items()}
            got = {tuple(np.roll([inv[x] for x in tr], -int(np.argmin([inv[x] for x in tr])))) for tr in expand_strip(new) if len(set(tr)) == 3}
            want = {tuple(np.roll(list(tr), -int(np.argmin(tr)))) for tr in expand_strip(seq) if len(set(tr)) == 3 and sel(tr)}
            assert got == want, (role, len(got), len(want), len(got ^ want))
            struct.pack_into(f'>{ni}H', out, n['index_offset'] + i0 * 2, *new)
            # vertices: skin copies, lifted along the skin normal; UV from (angle, arm length)
            u_, v_ = st1[v0:v0 + nv].view('>i2').reshape(nv, 12)[:, 3], st1[v0:v0 + nv].view('>i2').reshape(nv, 12)[:, 7]
            ulo, uhi, vlo, vhi = u_.min() / 16384, u_.max() / 16384, v_.min() / 16384, v_.max() / 16384
            # patch edge vertices (edges used by one selected triangle; skin seam duplicates matched by position)
            from collections import Counter
            key = {}
            for v in used: key[v] = min(w for w in used if np.linalg.norm(P[w] - P[v]) < 1e-4)
            ec = Counter(tuple(sorted((key[a], key[b]))) for tr in want for a, b in ((tr[0], tr[1]), (tr[1], tr[2]), (tr[2], tr[0])))
            edge = {v for v in used if any(c == 1 and key[v] in e for e, c in ec.items())}
            skT = SL._tris(dr, idx, ksk, V); half = np.radians(arc / 2)
            for i, sv in enumerate(used):
                nrm = np.array(struct.unpack_from('>3h', st1[sv], 0)) / 32767.0; p0 = P[sv]; tt, aa = t[sv], th[sv]; wts = st1[sv, 16:24].copy()
                if STRAIGHTEN and sv in edge:
                    rel = np.angle(np.exp(1j * (aa - cen[sg]))); rho = np.linalg.norm(P[sv] - arm.point(tt, aa, 0)[1])
                    dside = abs(abs(rel) - half) * rho; dtop = abs(tt - t0)
                    if dtop < dside and tt < arm.t_elbow: tt = t0                       # top edge -> straight line round the arm
                    elif tt < t1 - 1.0: aa = cen[sg] + np.sign(rel) * half               # side edge -> straight line along the arm
                    o_ = arm.point(tt, aa, 0.0)[1]; dv = arm.point(tt, aa, 1.0)[0] - o_
                    h = _raycast(o_, dv, P, skT)
                    if h is not None:
                        p0, ti, bc = h; tri = skT[ti]
                        nrm = sum(f * np.array(struct.unpack_from('>3h', st1[x], 0)) / 32767.0 for f, x in zip(bc, tri))
                        wts = SL._interp_weights(p0, skT, P, st1[:, 16:24], __import__('scipy.spatial', fromlist=['cKDTree']).cKDTree(P[skT].mean(1)), 3 if V > 4000 else 2)
                pos[v0 + i] = pos[sv]                                     # raw bytes: bit-identical to the skin vertex
                if LIFT or (STRAIGHTEN and sv in edge):
                    p = p0 + LIFT * nrm / (np.linalg.norm(nrm) + 1e-12)
                    q = np.clip(np.round((p - C) / S * 32767), -32767, 32767); struct.pack_into('>3h', pos[v0 + i], 0, *map(int, q))
                st1[v0 + i] = st1[sv]; st1[v0 + i, 16:24] = wts
                if STRAIGHTEN and sv in edge: struct.pack_into('>3h', st1[v0 + i], 0, *map(int, np.round(nrm / (np.linalg.norm(nrm) + 1e-12) * 32767)))
                rel = np.angle(np.exp(1j * (aa - cen[sg]))) / np.radians(arc) + 0.5          # 0..1 round the tape
                along = (tt - t0) / (t1 - t0)                                               # 0..1 along the arm
                struct.pack_into('>h', st1[v0 + i], 6, int(round((ulo + np.clip(rel, 0, 1) * (uhi - ulo)) * 16384)))
                struct.pack_into('>h', st1[v0 + i], 14, int(round((vlo + np.clip(along, 0, 1) * (vhi - vlo)) * 16384)))
            for i in range(len(used), nv):                        # unused vertices: park on the first one
                pos[v0 + i] = pos[v0]; st1[v0 + i] = st1[v0]
            rep[(sg, role)] = ('skin tris', len(want), 'verts', f'{len(used)}/{nv}', 'indices', f'{len([x for x in new])}/{ni}', 'segments', len(segs))
    out[s0['start']:s0['start'] + V * 8] = pos.tobytes(); out[s1['start']:s1['start'] + V * 24] = st1.tobytes()
    return bytes(out), rep
