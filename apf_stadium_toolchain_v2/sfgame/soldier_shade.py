"""SF39: baked sun / sky / floodlight shading for Soldier Field in Metro Stadium (cle_shade method, WM75-WM78).

stadium_aovis (DXN 2048x1024): c0 = sky visibility, c1 = sun visibility.  A 64 x 16 ramp patch is painted
into each scene's stadium_aovis (c1 rises with x, c0 with y) in a corner none of Metro's kept nodes use
(x 32..95, y 4..19), and every vertex / spectator gets the patch texel matching its own visibility.
Night: stadium_radiance holds the floodlight light in the same patch rows (stands rows 4-11, crowd 12-19).
"""
import math
import os, sys, pickle
import numpy as np
sys.path.insert(0, '/home/claude/tc/apf_stadium_toolchain'); sys.path.insert(0, '/home/claude/tc/apf_stadium_toolchain/tools')
import shadowmap as smod

METRO_SUN = {'day': (0.0, 0.966, 0.259), 'afternoon': (0.0, 0.574, 0.819)}     # toward the sun: Metro dry.StdS 248 / 1104 (north!)


sys.path.insert(0, '/home/claude/sf')
from chicago_exterior import STADIUM_AZ          # SF91: true azimuth of the model's +z (one place, shared with the surroundings)


def chicago_sun(hour_cdt, decl_deg=-8.0, lat=41.86, lon=87.62, eot_min=-14.0):
    """SF52: unit vector toward the sun at Soldier Field (game frame: +x "west" side, y up, +z "north" end), mid-October
    (declination -8 deg, equation of time -14 min), clock time in CDT (UTC-5).  SF91: the model's +z points to true
    azimuth STADIUM_AZ, so the sun's model azimuth = true azimuth - STADIUM_AZ."""
    solar_noon = 12.0 + (lon - 75.0) / 15.0 + eot_min / 60.0
    H = math.radians((hour_cdt - solar_noon) * 15.0)
    phi, dlt = math.radians(lat), math.radians(decl_deg)
    sin_el = math.sin(phi) * math.sin(dlt) + math.cos(phi) * math.cos(dlt) * math.cos(H)
    el = math.asin(sin_el)
    cos_az = (math.sin(dlt) - sin_el * math.sin(phi)) / (math.cos(el) * math.cos(phi))
    az = math.acos(max(-1.0, min(1.0, cos_az)))
    if H > 0:
        az = 2 * math.pi - az                      # afternoon: west of south
    az -= math.radians(STADIUM_AZ)                 # SF91: true -> model azimuth
    north, east = math.cos(el) * math.cos(az), math.cos(el) * math.sin(az)
    return (round(-east, 4), round(sin_el, 4), round(north, 4))


def true_az(v):
    """SF91 (checks): true compass bearing and elevation (deg) of a model-frame sun vector."""
    x, y, z = v
    return (math.degrees(math.atan2(-x, z)) + STADIUM_AZ) % 360.0, math.degrees(math.asin(y / math.sqrt(x * x + y * y + z * z)))


SUN_TIME = {'day': 13.5, 'afternoon': 15.75}       # SF52: ~1:30 pm and ~3:45 pm CDT kickoff-time suns
SUN = {tod: chicago_sun(h) for tod, h in SUN_TIME.items()}     # toward the sun, written into dry.StdS too


def write_stds(raw, tod):
    """dry.StdS with the sun direction (two copies, at 0x10 and 0xb0) set to SUN[tod]."""
    import struct
    out = bytearray(raw)
    for o in (0x10, 0xB0):
        old = struct.unpack_from('>3f', out, o)
        assert abs(sum(v * v for v in old) - 1.0) < 1e-3, (o, old)
        struct.pack_into('>3f', out, o, *SUN[tod])
    return bytes(out)
PATCH_X, PATCH_Y, PW, PH = 32, 4, 64, 16
SKY_LO, SKY_HI = 140, 255
SKY_FULL = 0.75
SOFT = 120.0
CACHE = '/home/claude/sfgame/shade_cache.pkl'
OCC_SKIP = {'grass', 'lamps', 'glass', 'tower_lamps', 'lux_glass'}
# SF59: the seating slope (the step surface you see between the seats).  Its triangles are big (one spans many
# rows), and its vertices sit right under the seats, so the seats shadowed some vertices and not others: the
# per-vertex light then swung from sunlit cream to sky-blue shade across a section in diagonal patches, which in the
# game read as seeing through the stands.  Now it is lit like the seats on it: sun and sky taken 70 cm above the
# surface with the seats left out of the shadow casters (big structures still shade it), and kept a little
# darker than open concrete (it is the space under the seats), with less sky so the shade is not blue.
UNDER_SEAT = {'slope'}
UNDER_LIFT = 70.0
UNDER_SUN_K = 0.70          # SF77 (user: black outlines round the seats): the slope seen through the seat cut-outs
UNDER_SKY_K = 0.90          # reads as light concrete, as in Metro (was 0.30 / 0.45: near black)
UNDER_SMOOTH = 1500.0       # cm: sun averaged over this radius, so a shadow edge does not cut diagonal patches
FLOOD_REF = 1.2e-3          # SF39: ~p90 of the raw floodlight on the seats (49 small lamps)
NIGHT_RAD = {'stands': (6.0, 30.0), 'crowd': (14.0, 46.0)}
WARM = np.array([1.0, 0.93, 0.82])

_state = {}


def setup(parts, banks, key):
    """parts: soldier_game parts (cm).  banks: lamp banks (centre/face in cm)."""
    _state['parts'], _state['banks'], _state['key'] = parts, banks, key


def _occluders(skip=()):
    T = []
    for k, g in _state['parts'].items():
        if k in OCC_SKIP or k in skip:
            continue
        P, N, UV, Tr = g.arrays()
        if len(Tr):
            T.append(P[Tr])
    return np.concatenate(T)


_maps = {}


def maps():
    if _maps:
        return _maps
    key = _state['key']
    if os.path.exists(CACHE):
        c = pickle.load(open(CACHE, 'rb'))
        if c.get('key') == key and c.get('sun') == SUN:      # SF91 (rule 4): keyed on the sun as well as the model
            _maps.update(c['maps']); return _maps
    T = _occluders()
    m = {tod: smod.ShadowMap(T, L, res=10.0) for tod, L in SUN.items()}
    m['sky'] = [smod.ShadowMap(T, d, res=25.0) for d in smod.SKY_DIRS]
    Tf = _occluders(skip={'steel', 'pole'})            # the lamp frames must not shadow their own beam
    m['flood'] = [(b, smod.ShadowMap(Tf, np.array(b['centre'], float) / np.linalg.norm(b['centre']), res=15.0)) for b in _state['banks']]
    _maps.update(m)
    pickle.dump({'key': key, 'sun': dict(SUN), 'maps': m}, open(CACHE, 'wb'))
    return _maps


_maps_ns = {}


def maps_noseats():
    if not _maps_ns:
        T = _occluders(skip={k for k in _state['parts'] if k.startswith('seat_')})
        for tod, L in SUN.items():
            _maps_ns[tod] = smod.ShadowMap(T, L, res=10.0)
        _maps_ns['sky'] = [smod.ShadowMap(T, d, res=25.0) for d in smod.SKY_DIRS]
        Tf = _occluders(skip={'steel', 'pole'} | {k for k in _state['parts'] if k.startswith('seat_')})
        _maps_ns['flood'] = [(b, smod.ShadowMap(Tf, np.array(b['centre'], float) / np.linalg.norm(b['centre']), res=15.0)) for b in _state['banks']]
    return _maps_ns


def visibility(P, N, tod, M=None):
    M = M or maps()
    P = np.asarray(P, float)
    offs = [np.zeros(3), np.array([SOFT, 0, 0]), np.array([-SOFT, 0, 0]), np.array([0, 0, SOFT]), np.array([0, 0, -SOFT])]
    sun = np.mean([M[tod].lit(P + o, N=N, bias=20.0) for o in offs], axis=0)
    if N is not None:
        L = np.array(SUN[tod]) / np.linalg.norm(SUN[tod])
        sun = sun * (np.asarray(N) @ L > -0.05)
    sky = np.mean([sm.lit(P, N=N, bias=40.0) for sm in M['sky']], axis=0)
    return sun, sky


def flood(P, N=None, M=None):
    P = np.asarray(P, float)
    raw = np.zeros(len(P))
    for b, sm in (M or maps())['flood']:
        c = np.array(b['centre'], float); f = np.array(b['face'], float); f /= np.linalg.norm(f)
        v = P - c; d = np.linalg.norm(v, axis=1) + 1e-6; u = v / d[:, None]
        cone = np.clip(u @ f, 0, 1) ** 3
        face = np.ones(len(P)) if N is None else np.clip(np.asarray(N) @ -f * 0.5 + 0.5, 0, 1)
        raw += cone * face * sm.lit(P, N=N, bias=30.0) / (d / 100.0) ** 2 * b.get('power', 1.0)
    return np.clip(raw / FLOOD_REF, 0, 1) ** 0.5


# SF92 (user: TG11 shadow rules on SF89, SF90's rules stripped): seats are sampled SEAT_LIFT above each seat
# vertex with no normal test (N = None), one light value per seat that only real casters shade (Tampa TG10/TG11:
# at the seat itself the soft-shadow taps land inside the row behind and the back-face test darkens whole seat
# backs).  The crowd is sampled at head height with N = None (as SF89).  Night uses the same lift.
SEAT_LIFT = 70.0


LIT_ROOMS = {'lux_room': ((0.45, 1.0), (0.85, 0.9))}     # SF65: lit skybox interiors: (day sun, sky), (night flood, sky)


def lm_uv(P, N, tod, role='stands', group=None):
    P = np.asarray(P, float)
    if group in LIT_ROOMS:
        (sd, kd), (fn, kn) = LIT_ROOMS[group]
        if tod == 'night':
            x = PATCH_X + 1 + fn * (PW - 3) + 0.5; y = PATCH_Y + 1 + kn * (PH // 2 - 3) + 0.5
        else:
            x = PATCH_X + 1 + sd * (PW - 3) + 0.5; y = PATCH_Y + 1 + kd * (PH - 3) + 0.5
        return np.tile([x / 2048.0, y / 1024.0], (len(P), 1))
    if group is not None and str(group).startswith('seat_'):     # SF92 (TG11 rule 2): lifted, no normal test
        P = P + np.array([0.0, SEAT_LIFT, 0.0])
        N = None
    under = group in UNDER_SEAT
    M = maps_noseats() if under else maps()
    if under:
        P = P + np.array([0.0, UNDER_LIFT, 0.0])
    if tod == 'night':
        sky = np.mean([sm.lit(P, N=N, bias=40.0) for sm in M['sky']], axis=0)
        fl = flood(P, N, M=M)
        k = np.clip(sky / SKY_FULL, 0, 1)
        if under:
            from scipy.spatial import cKDTree
            nb = cKDTree(P).query_ball_point(P, UNDER_SMOOTH)
            fl = np.array([fl[i].mean() for i in nb]); k = np.array([k[i].mean() for i in nb])
            fl, k = fl * 0.75, k * UNDER_SKY_K
        y0 = PATCH_Y + (0 if role == 'stands' else PH // 2)
        x = PATCH_X + 1 + fl * (PW - 3) + 0.5
        y = y0 + 1 + k * (PH // 2 - 3) + 0.5
        return np.stack([x / 2048.0, y / 1024.0], 1)
    sun, sky = visibility(P, N, tod, M=M)
    s = np.clip(sun, 0, 1); k = np.clip(sky / SKY_FULL, 0, 1)
    if under:
        from scipy.spatial import cKDTree
        nb = cKDTree(P).query_ball_point(P, UNDER_SMOOTH)
        s = np.array([s[i].mean() for i in nb]); k = np.array([k[i].mean() for i in nb])
        s, k = s * UNDER_SUN_K, k * UNDER_SKY_K
    x = PATCH_X + 1 + s * (PW - 3) + 0.5
    y = PATCH_Y + 1 + k * (PH - 3) + 0.5
    return np.stack([x / 2048.0, y / 1024.0], 1)


def patch_values(night=False):
    xs = np.arange(PW); ys = np.arange(PH)
    if night:
        c0 = np.zeros((PH, PW)); c1 = np.full((PH, PW), 255.0)
        for y in range(PH):
            yy = y % (PH // 2)
            c0[y] = SKY_LO + np.clip((yy - 1) / (PH // 2 - 3), 0, 1) * (SKY_HI - SKY_LO)
        return c0, c1
    c1 = np.clip((xs - 1) / (PW - 3), 0, 1) * 255
    c0 = SKY_LO + np.clip((ys - 1) / (PH - 3), 0, 1) * (SKY_HI - SKY_LO)
    return np.tile(c0[:, None], (1, PW)), np.tile(c1[None, :], (PH, 1))


def write_aovis_patch(meta_bytes, raw, night=False):
    import apf_inner
    from ground_aovis_make import bc4_block
    m = apf_inner.parse_txtr_metadata(meta_bytes)
    pitch_blocks = apf_inner._align_up(int(m['pitch_pixels']) // 4, 32)
    endian = int(m['endianness'])
    c0, c1 = patch_values(night)
    out = bytearray(raw)
    for by in range(PH // 4):
        for bx in range(PW // 4):
            s = (slice(by * 4, by * 4 + 4), slice(bx * 4, bx * 4 + 4))
            blk = apf_inner._endian_swap(bc4_block(c0[s]) + bc4_block(c1[s]), endian)
            o = apf_inner._tiled_2d_offset(PATCH_X // 4 + bx, PATCH_Y // 4 + by, pitch_blocks, 4)
            out[o:o + 16] = blk
    return bytes(out)


def write_night_radiance(raw):
    import apf_inner
    out = bytearray(raw)
    for y in range(PATCH_Y, PATCH_Y + PH):
        role = 'stands' if y < PATCH_Y + PH // 2 else 'crowd'
        y0 = PATCH_Y + (0 if role == 'stands' else PH // 2)
        k = np.clip((y - y0 - 1) / (PH // 2 - 3), 0, 1)
        for x in range(PATCH_X, PATCH_X + PW):
            fl = np.clip((x - PATCH_X - 1) / (PW - 3), 0, 1)
            lo, hi = NIGHT_RAD[role]
            rgb = np.clip(np.round((lo + (hi - lo) * fl) * (0.75 + 0.25 * k) * WARM), 0, 255).astype(int)
            o = apf_inner._tiled_2d_offset(x, y, 2048, 2)
            out[o:o + 4] = bytes((0, *rgb))
    return bytes(out)
