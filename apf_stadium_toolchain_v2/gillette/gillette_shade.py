#!/usr/bin/env python3
"""GS9 lighting pass for Gillette (the Soldier SF39 / SF92 method, README section 6).

* Foxborough sun for a mid-October 1:00 pm (day) and 4:25 pm (afternoon) EDT kickoff, turned by STADIUM_AZ.
* Per-vertex sun / sky visibility -> a 64 x 16 ramp patch painted into each scene's stadium_aovis
  (c1 = sun 0..255 along x, c0 = sky along y); every vertex's TEXCOORD0.zw points at its own texel.
* Night: floodlight visibility from the light trusses -> the same patch rows in stadium_radiance
  (stands rows, crowd rows), sky along y.
* Seats sampled 70 cm above the seat with no normal test; the seating slope lit 70 cm up without seats as
  casters and smoothed over 15 m (SF59 / SF77 / SF92).
* Crowd sampled at head height.
* dry.StdS: the sun direction at 0x10 and 0xB0 (day / afternoon).
* ground_aovis: field shadows (c1 = 135 in shadow) at Federals' fitted 18.25 cm per texel (tools/fit_ground.py:
  afternoon 1,107 mismatched floor texels at 18.25 vs 1,493 at 18.0, no axis flips).

Shadow maps are orthographic depth maps rendered with ext/raster2.c (fast), cached per sun + model key.
"""
from __future__ import annotations

import ctypes
import hashlib
import math
import os
import pickle
import sys
from pathlib import Path

import numpy as np

HERE = Path(__file__).resolve().parent
sys.path[:0] = [str(HERE.parent / 'tc' / 'apf_stadium_toolchain' / 'tools'), str(HERE.parent / 'tc' / 'apf_stadium_toolchain'), str(HERE)]
from gillette_frame import STADIUM_AZ          # noqa: E402  true azimuth of the model's +z (one place)

LAT, LON = 42.0909, 71.2643                     # Gillette Stadium (deg N, deg W)
SUN_TIME = {'day': 13.0, 'afternoon': 16.5}   # GS103 (user: the 4:25 DAL look -- field in the stands' shadow, sun on the upper east stands)
_SUN_TIME_SK1 = {'day': 13.0, 'afternoon': 15.0}   # SK1 (user): afternoon = sun out most of the game     # EDT: 1 pm kickoff; 3 pm (a 4:25 sun put the whole field in shade)
DECL, EOT = -8.0, -14.0                          # mid October


def foxborough_sun(hour_edt, decl_deg=DECL, lat=LAT, lon=LON, eot_min=EOT):
    """Unit vector toward the sun in the model frame (+x west side, y up, +z north end)."""
    solar_noon = 12.0 + (lon - 60.0) / 15.0 + eot_min / 60.0          # EDT = UTC-4 -> 60 W meridian
    H = math.radians((hour_edt - solar_noon) * 15.0)
    phi, dlt = math.radians(lat), math.radians(decl_deg)
    sin_el = math.sin(phi) * math.sin(dlt) + math.cos(phi) * math.cos(dlt) * math.cos(H)
    el = math.asin(sin_el)
    cos_az = (math.sin(dlt) - sin_el * math.sin(phi)) / (math.cos(el) * math.cos(phi))
    az = math.acos(max(-1.0, min(1.0, cos_az)))
    if H > 0:
        az = 2 * math.pi - az
    az -= math.radians(STADIUM_AZ)
    north, east = math.cos(el) * math.cos(az), math.cos(el) * math.sin(az)
    return (round(-east, 4), round(sin_el, 4), round(north, 4))


def true_az(v):
    x, y, z = v
    return (math.degrees(math.atan2(-x, z)) + STADIUM_AZ) % 360.0, math.degrees(math.asin(y / math.sqrt(x * x + y * y + z * z)))


SUN = {tod: foxborough_sun(h) for tod, h in SUN_TIME.items()}

# ---- patch (free area of Federals' stadium_aovis / radiance: only the moved scoreboards use the float16 lightmap) ----
PATCH_X, PATCH_Y, PW, PH = 32, 4, 64, 16
SKY_LO, SKY_HI = 175, 255          # GS15: brighter shade (in-game afternoon too murky)
SKY_FULL = 0.75
SOFT = 120.0
SEAT_LIFT = 70.0
UNDER_SEAT = {'slope'}
UNDER_LIFT, UNDER_SUN_K, UNDER_SKY_K, UNDER_SMOOTH = 70.0, 0.70, 0.90, 1500.0
OCC_SKIP = {'lamps', 'art_banner', 'art_gillette', 'art_stadium', 'art_ads', 'art_toyota'}
NIGHT_RAD = {'stands': (48.0, 120.0), 'crowd': (40.0, 85.0)}   # GS21: in-game night stands near black; under-deck lights as a floor
WARM = np.array([1.0, 0.98, 0.93])            # GS21: crowd read too orange at night
DUSK_LIT = {'glass', 'lamps', 'art_gillette', 'art_stadium'}
NIGHT_LIT = {'glass', 'lamps', 'art_gillette', 'art_stadium', 'art_banner'}
CACHE = Path('/tmp/gs/shade_cache.pkl')

# ---- fast orthographic depth maps ------------------------------------------------------------------------------
_lib = None


def _raster():
    global _lib
    if _lib is None:
        import render_views as R                 # compiles ext/raster2.c to /tmp/gs/bin/libraster2.so
        _lib = R.lib
    return _lib


class ShadowMap:
    def __init__(self, T, L, res=10.0, pad=200.0):
        L = np.asarray(L, float); self.L = L / np.linalg.norm(L)
        a = np.cross(self.L, [0.0, 1.0, 0.0] if abs(self.L[1]) < 0.9 else [1.0, 0.0, 0.0]); a /= np.linalg.norm(a)
        b = np.cross(self.L, a)
        self.a, self.b, self.res = a, b, res
        U = T @ a; V = T @ b; D = T @ self.L
        self.u0, self.v0 = U.min() - pad, V.min() - pad
        W = int((U.max() + pad - self.u0) / res) + 1; H = int((V.max() + pad - self.v0) / res) + 1
        self.dmin = D.min() - 1.0
        buf = np.ascontiguousarray(np.stack([(U - self.u0) / res, (V - self.v0) / res, D - self.dmin], -1)
                                   .astype(np.float32).reshape(-1, 9))
        ids = np.full(W * H, -1, np.int32); zb = np.zeros(W * H, np.float32)
        b0 = np.zeros(W * H, np.float32); b1 = np.zeros(W * H, np.float32)
        _raster().render(len(buf), buf.ctypes.data, W, H, ids.ctypes.data, zb.ctypes.data, b0.ctypes.data, b1.ctypes.data)
        d = zb.reshape(H, W)
        from scipy.ndimage import maximum_filter
        d = maximum_filter(d, size=2)                     # thin members still cast (conservative growth)
        self.depth = np.where(d > 0, d + self.dmin, -1e30).astype(np.float32)

    def lit(self, P, bias=25.0, N=None, offset=12.0):
        P = np.asarray(P, float)
        if N is not None:
            P = P + np.asarray(N, float) * offset
        P = P + self.L * 2.0
        x = ((P @ self.a - self.u0) / self.res).astype(int); y = ((P @ self.b - self.v0) / self.res).astype(int)
        H, W = self.depth.shape
        ok = (x >= 0) & (x < W) & (y >= 0) & (y < H)
        out = np.ones(len(P))
        dd = self.depth[np.clip(y, 0, H - 1), np.clip(x, 0, W - 1)]
        out[ok & (dd > (P @ self.L) + bias)] = 0.0
        return out


SKY_DIRS = [(0, 1, 0)] + [(np.cos(a) * 0.7071, 0.7071, np.sin(a) * 0.7071) for a in np.radians([0, 60, 120, 180, 240, 300])] \
    + [(np.cos(a) * 0.94, 0.342, np.sin(a) * 0.94) for a in np.radians([30, 90, 150, 210, 270, 330])]

_state, _maps, _maps_ns = {}, {}, {}


def setup(parts, banks):
    """parts: gillette_model parts (metres).  banks: flood banks [{'centre', 'face', 'power'}] in cm."""
    _state['parts'], _state['banks'] = parts, banks
    h = hashlib.sha256()
    for k in sorted(parts):
        P, _, _, T = parts[k].arrays()
        h.update(k.encode()); h.update(np.round(P, 2).tobytes()); h.update(np.asarray(T).tobytes())
    _state['key'] = h.hexdigest()[:16]
    _maps.clear(); _maps_ns.clear()


def _occluders(skip=()):
    T = []
    for k, g in _state['parts'].items():
        if k in OCC_SKIP or k in skip:
            continue
        P, N, UV, Tr = g.arrays()
        if len(Tr):
            T.append(P[Tr] * 100.0)
    return np.concatenate(T)


def _build(skip):
    T = _occluders(skip)
    m = {tod: ShadowMap(T, L, res=10.0) for tod, L in SUN.items()}
    m['sky'] = [ShadowMap(T, d, res=25.0) for d in SKY_DIRS]
    Tf = _occluders(set(skip) | {'steel'})                 # the trusses must not shadow their own beams
    m['flood'] = [(b, ShadowMap(Tf, np.array(b['centre'], float) / np.linalg.norm(b['centre']), res=15.0))
                  for b in _state['banks']]
    return m


def maps():
    if not _maps:
        key = (_state['key'], tuple(sorted(SUN.items())))
        if CACHE.exists():
            c = pickle.load(open(CACHE, 'rb'))
            if c.get('key') == key:
                _maps.update(c['maps']); _maps_ns.update(c['maps_ns'])
                return _maps
        _maps.update(_build(()))
        _maps_ns.update(_build({k for k in _state['parts'] if k.startswith('seat_')}))
        CACHE.parent.mkdir(parents=True, exist_ok=True)
        pickle.dump({'key': key, 'maps': dict(_maps), 'maps_ns': dict(_maps_ns)}, open(CACHE, 'wb'))
    return _maps


def visibility(P, N, tod, M):
    offs = [np.zeros(3), np.array([SOFT, 0, 0]), np.array([-SOFT, 0, 0]), np.array([0, 0, SOFT]), np.array([0, 0, -SOFT])]
    sun = np.mean([M[tod].lit(P + o, N=N, bias=20.0) for o in offs], axis=0)
    if N is not None:
        L = np.array(SUN[tod]) / np.linalg.norm(SUN[tod])
        sun = sun * (np.asarray(N) @ L > -0.05)
    sky = np.mean([sm.lit(P, N=N, bias=40.0) for sm in M['sky']], axis=0)
    return sun, sky


FLOOD_REF = [None]


def flood(P, N, M):
    raw = np.zeros(len(P))
    for b, sm in M['flood']:
        c = np.array(b['centre'], float); f = np.array(b['face'], float); f /= np.linalg.norm(f)
        v = P - c; d = np.linalg.norm(v, axis=1) + 1e-6; u = v / d[:, None]
        cone = np.clip(u @ f, 0, 1) ** 3
        face = np.ones(len(P)) if N is None else np.clip(np.asarray(N) @ -f * 0.5 + 0.5, 0, 1)
        raw += cone * face * sm.lit(P, N=N, bias=30.0) / (d / 100.0) ** 2 * b.get('power', 1.0)
    return raw


def lm_uv(P, N, tod, role='stands', group=None):
    """Lightmap UV (normalised) for vertices P (cm) with normals N."""
    P = np.asarray(P, float)
    M = maps()
    if group is not None and str(group).startswith('seat_'):
        P = P + np.array([0.0, SEAT_LIFT, 0.0]); N = None
    under = group in UNDER_SEAT
    if under:
        M = _maps_ns; P = P + np.array([0.0, UNDER_LIFT, 0.0])
    if role == 'crowd':
        N = None
    if tod == 'afternoon' and group in DUSK_LIT:       # GS31: lights on at dusk -- full sun + sky texel
        x = PATCH_X + 1 + (PW - 3) + 0.5 - 1.0; y = PATCH_Y + 1 + (PH - 3) + 0.5 - 1.0
        return np.tile([x / 2048.0, y / 1024.0], (len(P), 1))
    if tod == 'night' and group in NIGHT_LIT:           # GS30: self-lit at night (suite glass, lantern, lit signs)
        x = PATCH_X + 1 + (PW - 3) + 0.5 - 1.0; y = PATCH_Y + 1 + (PH // 2 - 3) + 0.5 - 1.0
        return np.tile([x / 2048.0, y / 1024.0], (len(P), 1))
    if tod == 'night':
        sky = np.mean([sm.lit(P, N=N, bias=40.0) for sm in M['sky']], axis=0)
        fl = np.clip(flood(P, N, M) / FLOOD_REF[0], 0, 1) ** 0.5
        k = np.clip(sky / SKY_FULL, 0, 1)
        if under:
            fl, k = _smooth(P, fl) * 0.75, _smooth(P, k) * UNDER_SKY_K
        y0 = PATCH_Y + (0 if role == 'stands' else PH // 2)
        x = PATCH_X + 1 + fl * (PW - 3) + 0.5
        y = y0 + 1 + k * (PH // 2 - 3) + 0.5
        return np.stack([x / 2048.0, y / 1024.0], 1)
    sun, sky = visibility(P, N, tod, M)
    s = np.clip(sun, 0, 1); k = np.clip(sky / SKY_FULL, 0, 1)
    if under:
        s, k = _smooth(P, s) * UNDER_SUN_K, _smooth(P, k) * UNDER_SKY_K
    x = PATCH_X + 1 + s * (PW - 3) + 0.5
    y = PATCH_Y + 1 + k * (PH - 3) + 0.5
    return np.stack([x / 2048.0, y / 1024.0], 1)


def _smooth(P, v):
    from scipy.spatial import cKDTree
    nb = cKDTree(P).query_ball_point(P, UNDER_SMOOTH)
    return np.array([v[i].mean() for i in nb])


def calibrate_flood(P_seats):
    """FLOOD_REF = p90 of the raw floodlight on the seats (SF39)."""
    raw = flood(np.asarray(P_seats, float) + [0, SEAT_LIFT, 0], None, maps())
    FLOOD_REF[0] = float(np.percentile(raw, 90)) or 1.0
    return FLOOD_REF[0]


def banks_from_lamp_rows(lamp_rows, every=4):
    """Flood banks along the truss lamp strips (metres -> cm): face inward and 0.45 down, like the glows."""
    banks = []
    for row in lamp_rows:
        line = np.asarray(row['line'], float); nin = np.asarray(row['inward'], float)
        for i in range(0, len(line), every):
            n = nin[min(i, len(nin) - 1)]; n = n / (np.linalg.norm(n) + 1e-9)
            f = np.array([n[0], -0.45, n[2]]); f /= np.linalg.norm(f)
            banks.append({'centre': (line[i] * 100.0).tolist(), 'face': f.tolist(), 'power': 1.0})
    return banks


# ---- texture writers ---------------------------------------------------------------------------------------------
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


AFTERNOON_SUN_RGB = (1.7, 1.7, 1.65)   # GS104 (user: still hard, long shadows at 4:25): field is in the stands' shade -- soft, mostly sky light
AFTERNOON_AMBIENT = (0.72, 0.74, 0.78)  # was the day rig's 0.42 grey
# GS104: the game's rig sun (players, their ground shadows) comes from high up, so player shadows stay short;
# the baked stadium light / field shade still use the real 4:30 pm sun (SUN)
def _steep(v, el_deg=72.0):
    import math
    v = np.asarray(v, float); h = np.array([v[0], 0.0, v[2]]); h /= max(np.linalg.norm(h), 1e-9)
    e = math.radians(el_deg); return tuple(float(c) for c in (h * math.cos(e) + np.array([0, math.sin(e), 0])))
PLAYER_SUN = {'afternoon': _steep(SUN['afternoon'])}
_AFTERNOON_SUN_RGB_SK1 = (3.95, 3.8, 3.45)   # SK1: near-day sun, slight warmth     # GS39: warm but not orange (broadcast frames)      # GS36: late-afternoon broadcast: warm low sun     # GS30: retail afternoon was 4.45 / 4.10 / 2.45 (orange sunset)


def write_stds(raw, tod, day_raw=None):
    """GS30: the afternoon takes the DAY rig's colours (ambient 0.42 grey, sky, fog, exposure tail) -- retail's
    afternoon is a sunset grade (ambient 0.26 / 0.23 / 0.10, sun 4.45 / 4.10 / 2.45) -- with a slightly warm sun
    and the afternoon sun direction."""
    import struct
    if tod == 'afternoon' and day_raw is not None:
        raw = day_raw
    out = bytearray(raw)
    if tod == 'afternoon' and day_raw is not None:
        struct.pack_into('>3f', out, 0x20, *AFTERNOON_SUN_RGB)
        struct.pack_into('>3f', out, 0x00, *AFTERNOON_AMBIENT)
    for o in (0x10, 0xB0):
        old = struct.unpack_from('>3f', out, o)
        assert abs(sum(v * v for v in old) - 1.0) < 1e-3, (o, old)
        struct.pack_into('>3f', out, o, *(PLAYER_SUN.get(tod) or SUN[tod]))
    return bytes(out)


# ---- ground map ----------------------------------------------------------------------------------------------------
GROUND_S = 18.25        # cm per texel (fitted on Federals' own maps)
RAMP = 300.0
SHADOW_C1 = 100.0          # GS39: broadcast shade stays fairly bright (DAL 4:25 frames)


def ground_maps(wall_loop_m, tod, night_c1=5.0, N=1024):
    """c0 (sky, 0 lit) and c1 (sun shadow) for ground_aovis: floor = inside the field wall loop (metres)."""
    from matplotlib.path import Path as MPath
    from PIL import Image, ImageDraw, ImageFilter
    from scipy.ndimage import distance_transform_edt
    c = (np.arange(N) + 0.5 - N / 2) * GROUND_S
    X, Z = np.meshgrid(c, c)                                  # rows = z, cols = x
    inside = MPath(np.asarray(wall_loop_m) * 100.0).contains_points(np.stack([X.ravel(), Z.ravel()], 1)).reshape(N, N)
    d = distance_transform_edt(~inside) * GROUND_S
    c0 = np.clip(d / RAMP, 0, 1) * 255
    if tod == 'night':
        return c0, np.maximum(np.full_like(c0, night_c1), c0)
    T = _occluders()
    L = np.array(SUN[tod], float); L /= np.linalg.norm(L)
    T = T[(T[..., 1] > 30).any(1)]
    t = T[..., 1] / L[1]; G = T - t[..., None] * L
    im = Image.new('L', (N * 2, N * 2), 0); dr = ImageDraw.Draw(im)
    cx = (G[..., 0] / GROUND_S + N / 2) * 2; cz = (G[..., 2] / GROUND_S + N / 2) * 2
    for a, b in zip(cx, cz):
        dr.polygon(list(zip(a, b)), fill=255)
    # close thin light leaks (gaps between section geometry project as long lit stripes; a real stand is solid)
    im = im.filter(ImageFilter.MaxFilter(21)).filter(ImageFilter.MinFilter(21))
    sh = np.asarray(im.filter(ImageFilter.GaussianBlur(2.4)).resize((N, N), Image.BOX), float)
    c1 = np.maximum(sh * (SHADOW_C1 / 255.0), c0)
    return c0, c1


if __name__ == '__main__':
    for tod, v in SUN.items():
        az, el = true_az(v)
        print(f'{tod:9s} sun {v}  true bearing {az:.0f} deg, {el:.0f} deg up')
