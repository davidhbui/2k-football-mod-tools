"""SS1 (user 2026-10-26): sleeve 1/2/3 (stock full-length sleeve) -> short-sleeve undershirt.  Same topology.
The stock long-sleeve draw (hi 12 / 30, lo 13 / 32) is kept EXACTLY as stock from the shoulder down to one of its own
rings ~CUT_BELOW_HEM cm below the jersey hem.  Every vertex below that ring is snapped onto the ring vertex nearest to
it in angle (position, normal, tangent, skin weights copied), so the lower sleeve's triangles collapse to zero area and
vanish; the cut is a clean stock ring, the visible part keeps the stock shape, density and skinning."""
import struct, numpy as np
import shoulder_reshape as SR
import sleeves_sl1 as SL

CUT_BELOW_HEM = 5.5     # cm: target ring position below the jersey hem


def apply(d, arms):
    n, m, s0, C, S, P, dr, idx = SR._mesh(d); V = m['vertex_count']; s1 = m['streams'][1]
    out = bytearray(d); st1 = np.frombuffer(bytes(out), np.uint8, V * 24, s1['start']).reshape(V, 24).copy()
    p0 = np.frombuffer(bytes(out), np.uint8, V * 8, s0['start']).reshape(V, 8).copy()
    rep = {}
    for sg, r in SL.roles(P, dr).items():
        arm = arms[sg]; k = r['undershirt']; v0, nv = dr[k][5], dr[k][6]; ids = np.arange(v0, v0 + nv)
        t, th, _ = arm.coords(P[ids]); target = arm.t_hem + CUT_BELOW_HEM
        # ring = densest 1.6 cm band of vertices within +-2.5 cm of the target
        cands = np.arange(target - 2.5, target + 2.5, 0.1)
        cnt = [np.sum(np.abs(t - c) < 0.8) for c in cands]; tr = float(cands[int(np.argmax(cnt))])
        ring = ids[np.abs(t - tr) < 0.8]; below = ids[t >= tr + 0.8]
        rth = th[np.isin(ids, ring)]
        for v in below:
            j = ring[np.argmin(np.abs(np.angle(np.exp(1j * (rth - th[v - v0])))))]
            p0[v] = p0[j]; st1[v] = st1[j]
        rep[sg] = (k, nv, 'ring t', round(tr, 1), 'ring verts', len(ring), 'collapsed', len(below))
    out[s0['start']:s0['start'] + V * 8] = p0.tobytes(); out[s1['start']:s1['start'] + V * 24] = st1.tobytes()
    return bytes(out), rep
