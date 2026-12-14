"""WM75: baked sun shadows + sky occlusion for Cleveland (day and afternoon).

stadium_aovis (DXN 2048x1024): c0 = sky visibility, c1 = sun visibility (255 = lit), calibrated on Landmark's own
geometry (afternoon: c1 183 where our shadow test says lit, 5 where it says shadowed).  We paint a 64 x 16 ramp
patch into each scene's stadium_aovis -- c1 rises with x, c0 with y -- and give every Cleveland vertex / seat the
lightmap UV inside the patch that matches its own sun and sky visibility, so shading interpolates smoothly.
"""
import os, pickle, numpy as np
import shadowmap as smod

LANDMARK_SUN = {'day': (0.0, 0.995, -0.102), 'afternoon': (-0.819, 0.574, 0.00243)}   # Landmark's stock dry.StdS (WM75-WM88)


def cleveland_sun(hour_edt, decl_deg=-8.0, lat=41.506, lon=81.699, eot_min=-14.0):
    """WM89: unit vector toward the sun at Cleveland Municipal Stadium (game frame: +x north, y up, +z east, as
    cle_exterior), mid-October (declination -8 deg, equation of time -14 min), clock time in EDT (UTC-4)."""
    import math
    solar_noon = 12.0 + (lon - 60.0) / 15.0 + eot_min / 60.0
    H = math.radians((hour_edt - solar_noon) * 15.0)
    phi, dlt = math.radians(lat), math.radians(decl_deg)
    sin_el = math.sin(phi) * math.sin(dlt) + math.cos(phi) * math.cos(dlt) * math.cos(H)
    el = math.asin(sin_el)
    cos_az = (math.sin(dlt) - sin_el * math.sin(phi)) / (math.cos(el) * math.cos(phi))
    az = math.acos(max(-1.0, min(1.0, cos_az)))
    if H > 0:
        az = 2 * math.pi - az                      # afternoon: west of south
    north, east = math.cos(el) * math.cos(az), math.cos(el) * math.sin(az)
    return (round(north, 4), round(sin_el, 4), round(east, 4))


# WM89 (toolchain rule: the real city's sun at kickoff time): Landmark's day sun was almost overhead (84 deg) and its
# afternoon sun due south.  Browns home games kicked off 1:00 pm / 4:00 pm EDT: day 2:30 pm = bearing 204 deg, 37 deg
# up; afternoon 4:45 pm = bearing 238 deg, 21 deg up.  Written into dry.StdS too (write_stds).
SUN_TIME = {'day': 14.5, 'afternoon': 16.75}
SUN = {tod: cleveland_sun(h) for tod, h in SUN_TIME.items()}     # toward the sun


def write_stds(raw, tod):
    """dry.StdS with the sun direction (two copies, at 0x10 and 0xb0) set to SUN[tod]."""
    import struct
    out = bytearray(raw)
    for o in (0x10, 0xB0):
        old = struct.unpack_from('>3f', out, o)
        assert abs(sum(v * v for v in old) - 1.0) < 1e-3, (o, old)
        struct.pack_into('>3f', out, o, *SUN[tod])
    return bytes(out)
OCCLUDERS = ['concrete', 'concrete_light', 'roof', 'padwall', 'metal', 'seat_red', 'seat_blue', 'seat_yellow',
             'scoreboard', 'ads', 'column', 'steps']
PATCH_X, PATCH_Y, PW, PH = 32, 900, 64, 16          # texels, block aligned (x 32..95, y 900..915)
SKY_LO, SKY_HI = 140, 255                           # c0 when fully covered .. open sky (Landmark shade avg 100, lit 150; kept brighter so the green steel under the roof still reads)
SKY_FULL = 0.75                                     # sky fraction that already counts as "open" (stands block the low sky)
CACHE = '/tmp/claude-0/cle_shade_cache.pkl'


def occluders(with_banks=False):
    from inplace import build
    parts, extra, hull = build()
    T = []
    for k in OCCLUDERS:
        P, N, UV, Tr = parts[k].arrays()
        if len(Tr):
            T.append(P[Tr])
    T = np.concatenate(T)
    return (T, extra['banks']) if with_banks else T


FLOOD_OCC = [k for k in OCCLUDERS if k != 'metal']   # the bank's own lattice must not shadow its beam


def flood_maps():
    """One shadow map per floodlight bank (direction field centre -> bank) + the banks."""
    M = maps()
    if 'flood' in M:
        return M['flood']
    from inplace import build
    parts, extra, hull = build()
    T = np.concatenate([parts[k].arrays()[0][parts[k].arrays()[3]] for k in FLOOD_OCC if len(parts[k].arrays()[3])])
    banks = extra['banks']
    fm = [(b, smod.ShadowMap(T, np.array(b['centre'], float) / np.linalg.norm(b['centre']), res=15.0)) for b in banks]
    M['flood'] = fm
    pickle.dump({'key': os.environ.get('CLE_SHADE_KEY', 'v1'), 'maps': dict(M)}, open(CACHE, 'wb'))
    return fm


FLOOD_REF = 1.6e-4          # raw value counted as fully lit (~p95 of the lower-deck crowd); sqrt curve lifts the lows


def flood(P, N=None):
    """0..1 floodlight light at P: beam cone of each bank x facing x 1/d^2 x shadow from the roof/decks."""
    P = np.asarray(P, float)
    raw = np.zeros(len(P))
    for b, sm in flood_maps():
        c = np.array(b['centre'], float); f = np.array(b['face'], float); f /= np.linalg.norm(f)
        v = P - c; d = np.linalg.norm(v, axis=1) + 1e-6; u = v / d[:, None]
        cone = np.clip(u @ f, 0, 1) ** 3                       # beams aimed at the field, softer off-axis
        face = np.ones(len(P)) if N is None else np.clip(np.asarray(N) @ -f * 0.5 + 0.5, 0, 1)
        vis = sm.lit(P, N=N, bias=30.0)
        raw += cone * face * vis / (d / 100.0) ** 2
    return np.clip(raw / FLOOD_REF, 0, 1) ** 0.5, raw


_maps = {}


def maps():
    if _maps:
        return _maps
    key = os.environ.get('CLE_SHADE_KEY', 'v1')
    if os.path.exists(CACHE):
        c = pickle.load(open(CACHE, 'rb'))
        if c.get('key') == key:
            _maps.update(c['maps']); return _maps
    T = occluders()
    m = {tod: smod.ShadowMap(T, L, res=10.0) for tod, L in SUN.items()}
    m['sky'] = [smod.ShadowMap(T, d, res=25.0) for d in smod.SKY_DIRS]
    _maps.update(m)
    pickle.dump({'key': key, 'maps': m}, open(CACHE, 'wb'))
    return _maps


SOFT = 120.0     # cm: sun visibility is averaged over a small cross of samples (soft edges on coarse rows)


def visibility(P, N, tod):
    M = maps()
    P = np.asarray(P, float)
    offs = [np.zeros(3), np.array([SOFT, 0, 0]), np.array([-SOFT, 0, 0]), np.array([0, 0, SOFT]), np.array([0, 0, -SOFT])]
    sun = np.mean([M[tod].lit(P + o, N=N, bias=20.0) for o in offs], axis=0)
    if N is not None:                                # faces turned away from the sun are not sunlit either
        L = np.array(SUN[tod]) / np.linalg.norm(SUN[tod])
        sun = sun * (np.asarray(N) @ L > -0.05)
    sky = np.mean([sm.lit(P, N=N, bias=40.0) for sm in M['sky']], axis=0)
    return sun, sky


def patch_uv(sun, sky):
    s = np.clip(sun, 0, 1); k = np.clip(sky / SKY_FULL, 0, 1)
    x = PATCH_X + 1 + s * (PW - 3) + 0.5
    y = PATCH_Y + 1 + k * (PH - 3) + 0.5
    return np.stack([x / 2048.0, y / 1024.0], 1)


NIGHT_COL = {'stands': 0.25, 'crowd': 0.75}       # WM77: night uses the patch rows only (sky = under-roof shade);
                                                   # left half of the columns = structure radiance, right half = crowd


def lm_uv(P, N, tod, role='stands'):
    if tod == 'night':
        M = maps(); P = np.asarray(P, float)
        sky = np.mean([sm.lit(P, N=N, bias=40.0) for sm in M['sky']], axis=0)
        fl, _ = flood(P, N)
        k = np.clip(sky / SKY_FULL, 0, 1)
        y0 = PATCH_Y + (0 if role == 'stands' else PH // 2)          # WM78: stands rows 900-907, crowd rows 908-915
        x = PATCH_X + 1 + fl * (PW - 3) + 0.5
        y = y0 + 1 + k * (PH // 2 - 3) + 0.5
        return np.stack([x / 2048.0, y / 1024.0], 1)
    sun, sky = visibility(P, N, tod)
    return patch_uv(sun, sky)


def patch_values(night=False):
    """c0, c1 for the patch texels (PH x PW)."""
    xs = np.arange(PW); ys = np.arange(PH)
    c1 = np.clip((xs - 1) / (PW - 3), 0, 1) * 255
    c0 = SKY_LO + np.clip((ys - 1) / (PH - 3), 0, 1) * (SKY_HI - SKY_LO)
    if night:
        c1 = np.full(PW, 255.0)
    return np.tile(c0[:, None], (1, PW)), np.tile(c1[None, :], (PH, 1))


def write_aovis_patch(meta_bytes, raw, night=False):
    """Return stadium_aovis block-1 bytes with the ramp patch encoded in place (DXN = two BC4 halves per 4x4)."""
    import apf_inner
    from ground_aovis_make import bc4_block
    m = apf_inner.parse_txtr_metadata(meta_bytes)
    pitch_blocks = apf_inner._align_up(int(m['pitch_pixels']) // 4, 32)
    endian = int(m['endianness'])
    c0, c1 = night_aovis_values() if night else patch_values()
    out = bytearray(raw)
    for by in range(PH // 4):
        for bx in range(PW // 4):
            s = (slice(by * 4, by * 4 + 4), slice(bx * 4, bx * 4 + 4))
            blk = apf_inner._endian_swap(bc4_block(c0[s]) + bc4_block(c1[s]), endian)
            o = apf_inner._tiled_2d_offset(PATCH_X // 4 + bx, PATCH_Y // 4 + by, pitch_blocks, 4)
            out[o:o + 16] = blk
    return bytes(out)


# WM78 night radiance (stored A,R,G,B in the 2048x1024 stadium_radiance map): x = floodlight light 0..1,
# rows = sky openness (under the roof the light is cut further); stands rows 900-907, crowd rows 908-915
NIGHT_RAD = {'stands': (6.0, 30.0), 'crowd': (14.0, 46.0)}     # (no flood, full flood) at open sky
WARM = np.array([1.0, 0.93, 0.82])


def night_rad_value(role, fl, k):
    lo, hi = NIGHT_RAD[role]
    return (lo + (hi - lo) * fl) * (0.75 + 0.25 * k) * WARM


def write_night_radiance(raw):
    import apf_inner
    out = bytearray(raw)
    for y in range(PATCH_Y, PATCH_Y + PH):
        role = 'stands' if y < PATCH_Y + PH // 2 else 'crowd'
        y0 = PATCH_Y + (0 if role == 'stands' else PH // 2)
        k = np.clip((y - y0 - 1) / (PH // 2 - 3), 0, 1)
        for x in range(PATCH_X, PATCH_X + PW):
            fl = np.clip((x - PATCH_X - 1) / (PW - 3), 0, 1)
            rgb = np.clip(np.round(night_rad_value(role, fl, k)), 0, 255).astype(int)
            o = apf_inner._tiled_2d_offset(x, y, 2048, 2)
            out[o:o + 4] = bytes((0, *rgb))
    return bytes(out)


def night_aovis_values():
    """c0 ramps with sky inside each half, c1 = 255 (night patch)."""
    c0 = np.zeros((PH, PW)); c1 = np.full((PH, PW), 255.0)
    for y in range(PH):
        yy = y % (PH // 2)
        c0[y] = SKY_LO + np.clip((yy - 1) / (PH // 2 - 3), 0, 1) * (SKY_HI - SKY_LO)
    return c0, c1
