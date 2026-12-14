"""SF39: strip builder that starts each strip at a chain end (fewest unused neighbours)
and tries every rotation of the seed, keeping the longest strip.  Same output format as
apf_scne_mesh_writer.triangles_to_strip (0xFFFF restarts, CCW winding kept)."""
import heapq
import numpy as np
RESTART = 0xFFFF


def triangles_to_strip_ends(tris):
    tris = [tuple(int(v) for v in t) for t in np.asarray(tris).reshape(-1, 3)]
    tris = [t for t in tris if len(set(t)) == 3]
    em = {}
    for i, (a, b, c) in enumerate(tris):
        for e in ((a, b), (b, c), (c, a)):
            em.setdefault(e, []).append(i)
    nb = [set() for _ in tris]
    for i, (a, b, c) in enumerate(tris):
        for e in ((b, a), (c, b), (a, c)):
            for j in em.get(e, []):
                if j != i:
                    nb[i].add(j)
    used = [False] * len(tris)
    deg = [len(n) for n in nb]
    heap = [(deg[i], i) for i in range(len(tris))]
    heapq.heapify(heap)

    def grow(strip, mark):
        taken = []
        while True:
            k = len(strip) - 2
            p, q = strip[-2], strip[-1]
            want = (p, q) if k % 2 == 0 else (q, p)
            f = None
            for c in em.get(want, []):
                if not used[c] and c not in mark:
                    f = c; break
            if f is None:
                return strip, taken
            a, b, c = tris[f]
            for r in ((a, b, c), (b, c, a), (c, a, b)):
                if (r[0], r[1]) == want:
                    strip.append(r[2]); break
            mark.add(f); taken.append(f)

    out = []
    while heap:
        d, s = heapq.heappop(heap)
        if used[s] or d != deg[s]:
            continue
        a, b, c = tris[s]
        best = None
        for r in ((a, b, c), (b, c, a), (c, a, b)):
            st, tk = grow(list(r), {s})
            if best is None or len(tk) > len(best[1]):
                best = (st, tk)
        st, tk = best
        for t in [s] + tk:
            used[t] = True
            for j in nb[t]:
                if not used[j]:
                    deg[j] -= 1
                    heapq.heappush(heap, (deg[j], j))
        if out:
            out.append(RESTART)
        out.extend(st)
    return out
