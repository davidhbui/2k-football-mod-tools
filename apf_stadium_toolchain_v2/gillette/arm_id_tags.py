"""ARMID (2026-10-26): identification build -- on the LEFT arm of the hi player model, every equipment draw gets a
visible tag so in-game shots tell which draw each roster value turns on.  Right arm untouched (reference).
  A = unchanged     B = puffed (radial x f)     C = slid along the arm (cm, + toward the shoulder)
Skin weights untouched (tags are for identification only, never shipped)."""
import struct, numpy as np
import shoulder_reshape as SR

# ARMID2: BOTH arms tagged (mirror pairs), and no piece left unchanged -- any equipped piece shows its tag.
#   B = puffed   C = slid toward the shoulder   C- = slid toward the hand   B+C = puffed and slid toward the shoulder
# draw (x<0 arm) <-> mirror draw (x>0 arm): (zone, tag, amount)
PAIRS = {(27, 9): ('elbow', 'B', 1.8), (28, 10): ('elbow', 'C', 5.0), (29, 11): ('elbow', 'C-', -5.0),
         (33, 15): ('forearm', 'B', 1.7), (34, 16): ('forearm', 'C', 4.0), (35, 17): ('forearm', 'C-', -4.0),
         (25, 7): ('wrist', 'B', 1.8), (26, 8): ('wrist', 'C', 4.0), (39, 21): ('wrist', 'C-', -3.0),
         (40, 22): ('wrist', 'B+C', (1.5, 4.0)), (23, 5): ('shoulder', 'B', 1.6), (32, 14): ('shoulder', 'C-', -4.0),
         (38, 20): ('hand', 'B', 1.6)}
TAGS = {}
for (l, r), t in PAIRS.items():
    TAGS[l] = t; TAGS[r] = t
SKIN = {-1: 24, 1: 6}


def apply(d):
    n, m, s0, C, S, P, dr, idx = SR._mesh(d)
    out = bytearray(d); rep = {}
    for k, (zone, tag, amt) in TAGS.items():
        v0, nv = dr[k][5], dr[k][6]; Q = P[v0:v0 + nv].copy()
        sg = 1 if Q[:, 0].mean() > 0 else -1; sk = P[dr[SKIN[sg]][5]:dr[SKIN[sg]][5] + dr[SKIN[sg]][6]]
        assert (np.sign(Q[:, 0]) == sg).all() and (np.sign(sk[:, 0]) == sg).all(), f'draw {k} side'
        cx = Q[:, 0].mean(); near = sk[np.abs(sk[:, 0] - cx) < 7]
        c = near.mean(0); u, s, vt = np.linalg.svd(near - c); a = vt[0]
        if a[0] * sg < 0: a = -a                              # +a = toward the hand (larger |x|)
        f, sl = (amt, 0.0) if tag == 'B' else (1.0, amt) if tag in ('C', 'C-') else (amt[0], amt[1])
        rel = Q - c; along = rel @ a
        perp = rel - along[:, None] * a[None]
        Q2 = c + along[:, None] * a[None] + f * perp - sl * a[None]        # + slide = toward the shoulder
        for j in range(nv):
            q = np.clip(np.round((Q2[j] - C) / S * 32767), -32767, 32767)
            struct.pack_into('>3h', out, s0['start'] + (v0 + j) * 8, *map(int, q))
        rep[k] = (zone, tag, nv, round(float(np.abs(Q2 - Q).max()), 1))
    return bytes(out), rep
