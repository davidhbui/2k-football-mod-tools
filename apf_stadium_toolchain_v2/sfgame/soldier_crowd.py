"""SF39: crowd (CDAN) for Soldier Field in Metro Stadium -- one spectator spot per real seat.

Uses the Cleveland generator (cleveland_crowd.build_cdan: section split to the template's 300 sections,
per-seat extras copied from the template, header seat count lowered) with Soldier's own seat spans:
sections = runs of bowl pieces per deck (below / above the walkway), spots every 50 cm on the pan.
Template: Metro's own crowdanchor (identical in 248 / 1104 / 543)."""
import os, sys, types
import numpy as np
os.environ.setdefault('CLE_FIELD_X', '0')
HERE = os.path.dirname(os.path.abspath(__file__))
TC = '/home/claude/tc/apf_stadium_toolchain'
sys.path.insert(0, HERE); sys.path.insert(0, TC); sys.path.insert(0, TC + '/tools')
TEMPLATE = '/mnt/user-data/uploads/APF Stadiums/Stadium Kit/scan/outer_0248/crowdanchor.CDAN.part0.bin'
SEAT_W = 0.5
PIECES_PER_SECTION = 3


def sections(spans):
    by = {}
    for (i, k, sa, sb, fa, fb, yk, col, deck) in spans:
        by.setdefault((deck, i // PIECES_PER_SECTION), []).append((sa, sb, fa, fb, yk))
    out = []
    for key in sorted(by):
        rows = by[key]
        pts, P2 = [], []
        for sa, sb, fa, fb, yk in rows:
            L = np.linalg.norm(sb - sa)
            ns = max(1, int(round(L / SEAT_W)))
            for s in range(ns):
                t = (s + 0.5) / ns
                q = (sa + (sb - sa) * t + fa + (fb - fa) * t) / 2          # pan centre
                pts.append((q[0] * 100, yk * 100 + 10.0, q[1] * 100))
            P2 += [(sa, yk), (sb, yk), (fa, yk), (fb, yk)]
        sa, sb, fa, fb, _ = rows[0]
        along = (sb - sa) / (np.linalg.norm(sb - sa) + 1e-9)
        front = (fa - sa) / (np.linalg.norm(fa - sa) + 1e-9)
        front = front - along * (front @ along); front /= np.linalg.norm(front) + 1e-9
        A = np.array([q @ along for q, _ in P2]); F = np.array([q @ front for q, _ in P2]); Y = np.array([y for _, y in P2])
        def at(a, f, y):
            q = along * a + front * f
            return (q[0] * 100, y * 100, q[1] * 100)
        yb, yf = Y.max(), Y.min()
        corners = np.array([at(A.min(), F.min(), yb), at(A.min(), F.max(), yf), at(A.max(), F.max(), yf), at(A.max(), F.min(), yb)])
        out.append((corners, np.array(pts)))
    return out


def build(spans, tod, out_path, lm=None):
    import cleveland_crowd as cc
    cands = sections(spans)
    cc.candidate_sections = lambda p=None: cands
    cc.SRC = TEMPLATE
    cc.LIT_UV = None
    if lm is not None:
        fake = types.ModuleType('cle_shade')
        fake.lm_uv = lambda P, N, t, role='crowd': lm(P, N, t, role=role)
        sys.modules['cle_shade'] = fake
        cc.SHADE = tod
    else:
        cc.SHADE = None
    data, cs = cc.build_cdan()
    open(out_path, 'wb').write(data)
    n, s, _, base, seats, secs = cc.parse(data)
    return n, s, len(cands)


if __name__ == '__main__':
    sys.path.insert(0, '/home/claude/sf')
    import soldier_model as sm
    sm.build()
    print(build(sm.P['_SEAT_SPANS'], None, '/home/claude/sfgame/out/crowd_test.cdan.bin'))
