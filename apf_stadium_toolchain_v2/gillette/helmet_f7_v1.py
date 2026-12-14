"""NB42: Schutt F7-style shell, same topology: one smooth outward space warp of every helmet_00 node
(shell, cages, visor, helmet_lo) on top of the 4 % size-up.  Features: squarer horizontal section (flatter
sides), longer front-to-back, a squared brow shelf over the facemask, a long rear 'tail' flaring back and down,
jaw flaps reaching further forward/down, slightly taller crown."""
import numpy as np
import helmet_warp as HW
HEAD = HW.HEAD
F = dict(scale=1.04, stretch_z=1.06, square=0.55, brow=1.4, tail_back=2.8, tail_down=1.2, tail_out=0.6,
         jaw_fwd=2.2, jaw_down=1.4, crown=0.6)


def sm(t):
    t = np.clip(t, 0, 1); return t * t * (3 - 2 * t)


def warp(p, f=F):
    p = np.atleast_2d(np.asarray(p, float))
    q = HEAD + (p - HEAD) * f['scale']
    q[:, 2] = HEAD[2] + (q[:, 2] - HEAD[2]) * f['stretch_z']
    x, y, z = q[:, 0], q[:, 1], q[:, 2]
    # squarer horizontal section: radius pushed out toward a superellipse at the diagonals, mid heights
    dx, dz = x - HEAD[0], z - HEAD[2]
    th = np.arctan2(dx, dz)
    c, s = np.abs(np.cos(th)), np.abs(np.sin(th))
    k = 1.0 / np.power(c ** 4 + s ** 4, 0.25) - 1.0          # 0 on axes, ~0.19 on diagonals
    wy = sm((y + 3.0) / 4.0) * sm((15.0 - y) / 5.0)
    g = 1 + f['square'] * k * wy
    q[:, 0] = HEAD[0] + dx * g; q[:, 2] = HEAD[2] + dz * g
    x, y, z = q[:, 0], q[:, 1], q[:, 2]
    # crown
    q[:, 1] += f['crown'] * sm((y - 8.0) / 10.0)
    # brow shelf above the facemask
    brow = sm((z - 8.0) / 4.0) * sm((y - 8.5) / 2.0) * sm((15.0 - y) / 3.0) * sm((8.0 - np.abs(x)) / 3.0)
    q[:, 2] += f['brow'] * brow
    # rear tail
    tail = sm((-z - 3.0) / 7.0) * sm((7.0 - y) / 9.0)
    q[:, 2] -= f['tail_back'] * tail
    q[:, 1] -= f['tail_down'] * tail * sm((2.0 - y) / 7.0)
    q[:, 0] += np.sign(x) * f['tail_out'] * tail
    # jaw flaps
    jaw = sm((1.5 - y) / 8.0) * sm((np.abs(x) - 5.0) / 4.0) * sm((z + 3.0) / 6.0)
    q[:, 2] += f['jaw_fwd'] * jaw; q[:, 1] -= f['jaw_down'] * jaw
    return q


def apply(src):
    old = HW.warp
    HW.warp = warp
    try:
        return HW.apply(src)
    finally:
        HW.warp = old
