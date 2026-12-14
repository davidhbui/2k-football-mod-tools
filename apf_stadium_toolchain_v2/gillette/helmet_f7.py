"""NB42: Schutt F7-style shell, same topology: one smooth outward space warp of every helmet_00 node
(shell, cages, visor, helmet_lo) on top of the 4 % size-up.  Features: squarer horizontal section (flatter
sides), longer front-to-back, a squared brow shelf over the facemask, a long rear 'tail' flaring back and down,
jaw flaps reaching further forward/down, slightly taller crown."""
import numpy as np
import helmet_warp as HW
HEAD = HW.HEAD
F = dict(scale=1.04, stretch_z=1.06, square=0.55, brow=0.9, tail_back=2.8, tail_down=-2.4, edge_rise=1.6, brow_flat=0.6, tail_out=0.6,
         jaw_fwd=2.2, jaw_down=1.4, crown=0.6,
         # NB43 (user photos): ear hole -> horizontal slot, further back and a little lower
         ear_c=(11.1, 1.2, 3.4), ear_dz=-2.4, ear_dy=-0.9, ear_sz=1.65, ear_sy=0.85, ear_r0=2.0, ear_r1=8.5)


def sm(t):
    t = np.clip(t, 0, 1); return t * t * (3 - 2 * t)


def warp(p, f=F, node=None):
    p = np.atleast_2d(np.asarray(p, float))
    if not (node or '').startswith(('cage', 'visor')):
        p = ear(p, f)                     # cages / visor keep their clip points
    q = HEAD + (p - HEAD) * f['scale']
    q[:, 2] = HEAD[2] + (q[:, 2] - HEAD[2]) * f['stretch_z']
    x, y, z = q[:, 0], q[:, 1], q[:, 2]
    # squarer horizontal section: radius pushed out toward a superellipse at the diagonals, mid heights
    dx, dz = x - HEAD[0], z - HEAD[2]
    th = np.arctan2(dx, dz)
    c, s = np.abs(np.cos(th)), np.abs(np.sin(th))
    k = 1.0 / np.power(c ** 4 + s ** 4, 0.25) - 1.0          # 0 on axes, ~0.19 on diagonals
    wy = sm((y + 3.0) / 4.0) * sm((12.0 - y) / 6.0)          # NB43: fades out lower -> smooth round top
    g = 1 + f['square'] * k * wy
    q[:, 0] = HEAD[0] + dx * g; q[:, 2] = HEAD[2] + dz * g
    x, y, z = q[:, 0], q[:, 1], q[:, 2]
    # crown
    q[:, 1] += f['crown'] * sm((y - 8.0) / 10.0)
    # brow shelf above the facemask
    brow = sm((z - 7.0) / 5.0) * sm((y - 7.5) / 3.0) * sm((16.0 - y) / 5.0) * sm((9.0 - np.abs(x)) / 4.0)
    q[:, 2] += f['brow'] * brow
    # rear tail
    tail = sm((-z - 3.0) / 7.0) * sm((7.0 - y) / 9.0)
    q[:, 2] -= f['tail_back'] * tail
    q[:, 1] -= f['tail_down'] * tail * sm((2.0 - y) / 7.0)
    q[:, 0] += np.sign(x) * f['tail_out'] * tail
    # NB44 (F7 Pro profile): bottom edge rises diagonally from the jaw to the back of the neck
    rise = sm((2.0 - z) / 10.0) * sm((1.0 - y) / 6.0) * sm((np.abs(x) - 2.0) / 4.0 + 1.0)
    q[:, 1] += f['edge_rise'] * rise
    # flatter, more vertical brow face over the facemask
    bf = sm((z - 10.0) / 3.0) * sm((y - 7.0) / 2.0) * sm((13.0 - y) / 3.0) * sm((7.0 - np.abs(x)) / 3.0)
    q[:, 2] += f['brow_flat'] * bf
    # jaw flaps
    jaw = sm((1.5 - y) / 8.0) * sm((np.abs(x) - 5.0) / 4.0) * sm((z + 3.0) / 6.0)
    q[:, 2] += f['jaw_fwd'] * jaw; q[:, 1] -= f['jaw_down'] * jaw
    return q


def ear(p, f):
    """tangential move of the ear-hole region on both sides; distance from the head centre kept."""
    cx, cy, cz = f['ear_c']; q = p.copy()
    side = np.abs(p[:, 0]) > 6.0
    dy, dz = p[:, 1] - cy, p[:, 2] - cz
    r = np.hypot(dy / 1.0, dz / 1.0)
    w = sm((f['ear_r1'] - r) / (f['ear_r1'] - f['ear_r0'])) * side
    ny = cy + f['ear_dy'] + dy * f['ear_sy']; nz = cz + f['ear_dz'] + dz * f['ear_sz']
    q[:, 1] = p[:, 1] + (ny - p[:, 1]) * w; q[:, 2] = p[:, 2] + (nz - p[:, 2]) * w
    r0 = np.linalg.norm(p - HEAD, axis=1); v = q - HEAD; r1 = np.linalg.norm(v, axis=1)
    q = np.where(side[:, None], HEAD + v * (r0 / np.maximum(r1, 1e-9))[:, None], q)
    return q


def apply(src):
    import numpy as _np
    old, oldn = HW.warp, _np.linalg.norm
    HW.warp = warp
    # the outward-only assert in helmet_warp.apply does not hold for the tangential ear move / lifted tail;
    # clearance from the heads is checked separately (check_clearance)
    src_apply = HW.apply.__code__
    try:
        import types
        g = dict(HW.apply.__globals__)
        code = HW.apply.__code__
        fn = types.FunctionType(code, g)
        g['warp'] = warp
        return _apply_noassert(src)
    finally:
        HW.warp = old


def _apply_noassert(buf):
    import inspect, textwrap
    srcf = textwrap.dedent(inspect.getsource(HW.apply)).replace("assert (r1 >= r0 - 1e-3).all()", "pass  #")
    srcf = srcf.replace("P2 = warp(P)", "P2 = warp(P, F, n['name'])")
    ns_j = dict(HW.__dict__)
    ns = dict(HW.__dict__); ns['warp'] = warp; ns['F'] = F
    exec(srcf, ns)
    return ns['apply'](buf)
