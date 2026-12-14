"""SS2 (user 2026-10-26): sleeve 1/2/3 (stock full-length sleeve) -> short-sleeve undershirt.  Same topology.
The stock long-sleeve draw (hi 12 / 30, lo 13 / 32) is kept EXACTLY as stock from the shoulder down to one of its own
rings ~CUT_BELOW_HEM cm below the jersey hem.  Every vertex below that ring goes to ONE point: the centre of the ring,
inside the arm (SS2; SS1 snapped each to its nearest ring vertex, which left flaps across the cuff).  Triangles wholly
below collapse to that point, triangles touching the ring become a flat cap across the inside of the arm (hidden by the
skin), so the visible hem is exactly the stock ring and the visible part keeps the stock shape, density and skinning."""
import struct, numpy as np
import shoulder_reshape as SR
import sleeves_sl1 as SL

KEPT_LIFT = 0.0         # T6: exact stock again (the T5 1 mm lift depth-fought with the skin in game)
_T5_KEPT_LIFT = 0.10        # T5: cm the visible short sleeve is raised along the skin normal so it draws over the
                        # painted-on tape (0.05 cm) where they overlap
CUT_BELOW_HEM = {'hi': 7.2, 'lo': 10.0}   # cm below the jersey hem: cut heights that leave a clean stock ring as the hem
                                         # (searched: other heights leave a notch where a long stock triangle crosses the cut)


def apply(d, arms, ref=None):
    """ref: the unmodified mesh to detect the pieces on (other pieces may already have been moved)."""
    n, m, s0, C, S, P, dr, idx = SR._mesh(d); V = m['vertex_count']; s1 = m['streams'][1]
    out = bytearray(d); st1 = np.frombuffer(bytes(out), np.uint8, V * 24, s1['start']).reshape(V, 24).copy()
    p0 = np.frombuffer(bytes(out), np.uint8, V * 8, s0['start']).reshape(V, 8).copy()
    rep = {}
    for sg, r in SL.roles(*(SR._mesh(ref)[5:7] if ref else (P, dr))).items():
        arm = arms[sg]; k = r['undershirt']; v0, nv = dr[k][5], dr[k][6]; ids = np.arange(v0, v0 + nv)
        t, th, _ = arm.coords(P[ids]); tr = arm.t_hem + CUT_BELOW_HEM['hi' if V > 4000 else 'lo']
        below = ids[t >= tr]
        T = SL._tris(dr, idx, k, V); T = T[(T >= v0).all(1) & (T < v0 + nv).all(1)]
        mixed = T[np.isin(T, below).any(1) & ~np.isin(T, below).all(1)]
        ring = np.unique(mixed[~np.isin(mixed, below)])            # kept vertices on the hem
        ctr = P[ring].mean(0)                                    # ring centre: inside the arm
        q = np.clip(np.round((ctr - C) / S * 32767), -32767, 32767).astype(int)
        j = ring[np.argmin(np.linalg.norm(P[ring] - ctr, axis=1))]  # skin weights / basis from a ring vertex
        for v in below:
            p0[v] = p0[j]; struct.pack_into('>3h', p0[v], 0, *map(int, q)); st1[v] = st1[j]
        if KEPT_LIFT:
            for v in ids[~np.isin(ids, below)]:
                nrm = np.array(struct.unpack_from('>3h', st1[v], 0)) / 32767.0; nrm /= np.linalg.norm(nrm) + 1e-12
                qq = np.clip(np.round((P[v] + KEPT_LIFT * nrm - C) / S * 32767), -32767, 32767)
                struct.pack_into('>3h', p0[v], 0, *map(int, qq))
        rep[sg] = (k, nv, 'cut t', round(tr, 1), 'ring verts', len(ring), 'collapsed', len(below))
    out[s0['start']:s0['start'] + V * 8] = p0.tobytes(); out[s1['start']:s1['start'] + V * 24] = st1.tobytes()
    return bytes(out), rep
