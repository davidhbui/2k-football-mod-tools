#!/usr/bin/env python3
"""FX1: Foxborough surroundings for Gillette Stadium, built into the shared RURAL exterior set
(exterior_rural_{dry,snow,night}.iff = rows 1424 / 597 / 664; one node 'exterior_saved:Rural_exterior').

The game shows the rural set behind Gillette (the Patriots' city is RURAL in the user's roster); the user chose to
rewrite it (2026-10-19), knowing every rural-city home team gets these surroundings.

Model frame (metres, as gillette_model): +z = north end (lighthouse), +x = west sideline.  Layout from the aerial
notes in Gillette-Stadium-2026.md: forest all round; parking east and west (Route 1 beyond the west lots);
Patriot Place retail along the west side and round the lighthouse plaza to the north; practice bubble and water tower
north-east; practice fields beyond the south end.

Writer = Cleveland / Chicago ext_build method: release the node, free its mesh chunk, replace_node_mesh inside it
(never appended, parts keep their length).  No depth test in exteriors: draws go far -> near
(ground, tree rings, tree clumps, buildings).
Textures (own paintings; the game's own tree card is kept): ground map -> tex 0 (256^2), facade atlas -> tex 2
(256^2).  Brightness matched per variant to the original slot (snow ground stays white round the lots).
"""
from __future__ import annotations

import math
import struct
import sys
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw, ImageFilter

HERE = Path(__file__).resolve().parent
sys.path[:0] = [str(HERE.parent / 'tc' / 'apf_stadium_toolchain' / 'tools'), str(HERE.parent / 'tc' / 'apf_stadium_toolchain'),
                str(HERE)]
from apf_scne_mesh_writer import ScenePart, NewMesh      # noqa: E402
import tex_patch as tp                                   # noqa: E402
from extmat import mat_tex                               # noqa: E402

PKGS = {'dry': ('exterior_rural_dry.iff', 0xeb692ec2, 1424),
        'snow': ('exterior_rural_snow.iff', 0x62dce4ad, 597),
        'night': ('exterior_rural_night.iff', 0x6d522a66, 664)}
NODE = 'exterior_saved:Rural_exterior'
M_GROUND, M_BLD, M_TREE = 0, 3, 5          # tex 0 (256^2 DXT1), tex 2 (256^2 DXT1), tex 3 (512x256 tree card, kept)
R_OUT = 780.0                              # ground disk radius
GROUND_TEX = 1024                          # painted at 4x, written at 256

# ---- layout ------------------------------------------------------------------------------------------------------
# boxes: (style, cx, cz, half x, half z, height)
BUILDINGS = [
    # Patriot Place South: retail / cinema strip along the west side, between the stadium lots and Route 1
    ('retail_a', 222, -205, 20, 42, 9), ('retail_b', 228, -110, 24, 38, 13), ('retail_a', 230, -25, 18, 32, 9),
    ('retail_b', 222, 60, 20, 34, 10),
    # Patriot Place North round the lighthouse plaza
    ('hall', 55, 300, 34, 24, 16), ('retail_a', 130, 268, 28, 20, 9), ('retail_b', 196, 214, 24, 30, 10),
    ('bass', 255, 318, 44, 34, 14), ('hotel', 150, 372, 30, 16, 26), ('retail_a', -10, 338, 30, 18, 9),
    # practice facility field house beyond the south end
    ('retail_b', 20, -352, 42, 14, 10),
]
BUBBLE = (-230, 262, 42, 66, 25)            # indoor practice bubble (cx, cz, hx, hz, height)
TANK = (-300, 352)                          # water tower
# parking lots (polygons, model metres)
LOTS = [
    [(-150, -330), (-150, 330), (-470, 330), (-470, -330)],                     # east
    [(-60, -330), (-300, -330), (-300, -470), (-60, -470)],                      # south-east
    [(330, -310), (520, -310), (520, 260), (330, 260)],                         # west of Route 1
    [(-60, -380), (250, -380), (250, -470), (-60, -470)],                         # south, beyond the practice fields
    [(130, -280), (190, -280), (190, 150), (130, 150)],                          # between stadium and Patriot Place
]
PLAZA = [(-70, 140), (130, 140), (130, 255), (-70, 255)]                         # lighthouse plaza
PP_PAVE = [(185, -270), (265, -270), (265, 360), (300, 400), (60, 410), (-50, 380), (-50, 255), (185, 255)]
FIELDS = [(-35, -300, 20, 54), (40, -300, 20, 54), (110, -300, 20, 54)]          # practice fields (cx, cz, hw, hl)


def route1(z):
    return 300.0 + 0.06 * z


# ---- geometry ----------------------------------------------------------------------------------------------------
def footprint(nang=48):
    """outermost covered radius of the stadium model below 1.5 m, per angle (+ 2.5 m) -- the ground's inner edge."""
    import gillette_model as GM
    parts = GM.build()
    pts = []
    for p in parts.values():
        P, N, UV, T = p.arrays()
        if len(T):
            tri = P[T]
            low = tri[(tri[:, :, 1] < 1.5).any(1)].reshape(-1, 3)
            pts.append(low)
    P = np.concatenate(pts)
    ang = np.arctan2(P[:, 0], P[:, 2]); rad = np.hypot(P[:, 0], P[:, 2])
    out = []
    for k in range(nang):
        a = -math.pi + 2 * math.pi * k / nang
        d = np.abs((ang - a + math.pi) % (2 * math.pi) - math.pi)
        m = d < math.radians(360 / nang)
        out.append((rad[m].max() if m.any() else 120.0) + 2.5)
    return np.array(out)


def gtex_uv(x, z):
    return ((x + R_OUT) / (2 * R_OUT), (R_OUT - z) / (2 * R_OUT))


class Mesh:
    def __init__(self):
        self.P, self.N, self.UV = [], [], []
        self.runs = []                     # [(material, [tris])]

    def run(self, mat):
        if not self.runs or self.runs[-1][0] != mat:
            self.runs.append((mat, []))
        return self.runs[-1][1]

    def quad(self, mat, c4, uv4, nrm):
        b = len(self.P)
        for p, uv in zip(c4, uv4):
            self.P.append(np.asarray(p, float)); self.N.append(np.asarray(nrm, float)); self.UV.append(uv)
        Pa = np.array(self.P[b:b + 4])
        t1, t2 = (b, b + 1, b + 2), (b, b + 2, b + 3)
        if np.cross(Pa[1] - Pa[0], Pa[2] - Pa[0]) @ np.asarray(nrm, float) < 0:
            t1, t2 = (b, b + 2, b + 1), (b, b + 3, b + 2)
        self.run(mat).extend([t1, t2])


ATLAS_TILES = ['retail_a', 'retail_b', 'hotel', 'hall', 'bass', 'bubble', 'tank', 'roof', 'roof_green', 'roof_white']


def tile_uv(name):
    k = ATLAS_TILES.index(name); i, j = k % 4, k // 4
    px = 256 / 4
    return ((i * px + 2) / 256, (j * px + 2) / 256, ((i + 1) * px - 2) / 256, ((j + 1) * px - 2) / 256)


def vertical_items():
    """[(distance, kind, corners4, uv4, normal, material)] for every face seen from the stadium."""
    items = []

    def face(c4, style, nrm, mat=M_BLD, uv=None):
        c = np.array(c4, float); fc = c.mean(0)
        if uv is None:
            u0, v0, u1, v1 = tile_uv(style)
            uv = [(u0, v1), (u1, v1), (u1, v0), (u0, v0)]
        items.append((float(np.hypot(fc[0], fc[2])), c, uv, np.asarray(nrm, float), mat))

    def box(style, cx, cz, hx, hz, h, roof='roof'):
        x0, x1, z0, z1 = cx - hx, cx + hx, cz - hz, cz + hz
        sides = [((x0, z0), (x1, z0), (0, -1)), ((x1, z0), (x1, z1), (1, 0)), ((x1, z1), (x0, z1), (0, 1)),
                 ((x0, z1), (x0, z0), (-1, 0))]
        for (ax, az), (bx, bz), (nx, nz) in sides:
            n = np.array([nx, 0, nz], float)
            mid = np.array([(ax + bx) / 2, 0, (az + bz) / 2])
            if n @ (-mid) <= 0.02 * np.linalg.norm(mid):
                continue                                  # faces away from the stadium
            face([(ax, 0, az), (bx, 0, bz), (bx, h, bz), (ax, h, az)], style, n)
        u0, v0, u1, v1 = tile_uv(roof)
        face([(x0, h, z0), (x1, h, z0), (x1, h, z1), (x0, h, z1)], roof, (0, 1, 0),
             uv=[(u0, v0), (u1, v0), (u1, v1), (u0, v1)])

    for st, cx, cz, hx, hz, h in BUILDINGS:
        box(st, cx, cz, hx, hz, h, roof='roof_green' if st == 'bass' else 'roof')
    # practice bubble: low walls + two sloped roof halves along its long axis (z)
    cx, cz, hx, hz, h = BUBBLE
    wall = 6.0
    box('bubble', cx, cz, hx, hz, wall, roof='roof_white')
    u0, v0, u1, v1 = tile_uv('roof_white')
    for sgn in (-1, 1):
        xe = cx + sgn * hx
        n = np.array([sgn * (h - wall), hx, 0.0]); n /= np.linalg.norm(n)
        face([(xe, wall, cz - hz), (cx, h, cz - hz), (cx, h, cz + hz), (xe, wall, cz + hz)], 'roof_white', n,
             uv=[(u0, v1), (u0, v0), (u1, v0), (u1, v1)])
    # water tower: column + tank, 8-sided, faces toward the stadium only
    tx, tz = TANK
    for r_, y0, y1, st in ((2.5, 0, 30, 'tank'), (9.0, 30, 44, 'tank')):
        for k in range(8):
            a0, a1 = 2 * math.pi * k / 8, 2 * math.pi * (k + 1) / 8
            am = (a0 + a1) / 2
            n = np.array([math.cos(am), 0, math.sin(am)])
            if n @ np.array([-tx, 0, -tz]) <= 0:
                continue
            p0 = (tx + r_ * math.cos(a0), tz + r_ * math.sin(a0)); p1 = (tx + r_ * math.cos(a1), tz + r_ * math.sin(a1))
            face([(p0[0], y0, p0[1]), (p1[0], y0, p1[1]), (p1[0], y1, p1[1]), (p0[0], y1, p0[1])], st, n)
    return items


def tree_cards():
    """tree line rings (forest edge) + clumps between the lots: cards facing the stadium, far -> near."""
    out = []
    rng = np.random.default_rng(7)
    for r0, w, h, phase in ((640, 56, 24, 0.5), (530, 40, 20, 0.0)):
        n = int(2 * math.pi * r0 / (w * 0.92))
        for k in range(n):
            a = 2 * math.pi * (k + phase) / n
            r = r0 + rng.uniform(-20, 20)
            out.append((r, a, w * rng.uniform(0.9, 1.1), h * rng.uniform(0.85, 1.15)))
    # clumps: woods between the lots and round the practice fields (model metres, centre of each card)
    for x, z in ((-120, -420), (-20, -500), (300, -400), (-520, 0), (-380, 400), (60, 470), (300, 450), (420, 350),
                 (560, -150), (-480, -380), (-90, 420), (180, -470)):
        out.append((math.hypot(x, z), math.atan2(x, z), 44, 19))
    cards = []
    for r, a, w, h in out:
        cx, cz = r * math.sin(a), r * math.cos(a)
        n = -np.array([math.sin(a), 0, math.cos(a)])              # faces the stadium
        t = np.array([math.cos(a), 0, -math.sin(a)])              # left -> right seen from the stadium
        c = np.array([cx, 0, cz])
        pa, pb = c - t * w / 2, c + t * w / 2
        corners = [(pa[0], -1.0, pa[2]), (pb[0], -1.0, pb[2]), (pb[0], h, pb[2]), (pa[0], h, pa[2])]
        cards.append((r, np.array(corners), [(0, 1), (1, 1), (1, 0), (0, 0)], n, M_TREE))
    return cards


def geometry():
    M = Mesh()
    # 1. ground disk: inner edge = stadium footprint, rings out to R_OUT (one draw, planar map UVs)
    fp = footprint()
    nang = len(fp)
    rings = [fp, np.maximum(fp + 60, 300.0), np.full(nang, 500.0), np.full(nang, R_OUT)]
    base = len(M.P)
    for rr in rings:
        for k in range(nang):
            a = -math.pi + 2 * math.pi * k / nang
            x, z = rr[k] * math.sin(a), rr[k] * math.cos(a)
            M.P.append(np.array([x, 0.0, z])); M.N.append(np.array([0, 1.0, 0])); M.UV.append(gtex_uv(x, z))
    tris = M.run(M_GROUND)
    for i in range(len(rings) - 1):
        for k in range(nang):
            a, b = base + i * nang + k, base + i * nang + (k + 1) % nang
            c, d = base + (i + 1) * nang + (k + 1) % nang, base + (i + 1) * nang + k
            for t in ((a, b, c), (a, c, d)):
                pa, pb, pc = (M.P[j] for j in t)
                if np.cross(pb - pa, pc - pa)[1] < 0:
                    t = (t[0], t[2], t[1])
                tris.append(t)
    # 2. trees far -> near, then 3. buildings far -> near
    for group in (tree_cards(), vertical_items()):
        for _, c4, uv, n, mat in sorted(group, key=lambda q: -q[0]):
            M.quad(mat, c4, uv, n)
    return M


# ---- textures ----------------------------------------------------------------------------------------------------
def _poly(d, pts, fill):
    d.polygon([g2p(x, z) for x, z in pts], fill=fill)


def g2p(x, z):
    u, v = gtex_uv(x, z)
    return (u * GROUND_TEX, v * GROUND_TEX)


def ground(variant):
    rng = np.random.default_rng(3)
    S = GROUND_TEX
    snow = variant == 'snow'
    # forest floor / grass base, mottled
    base = np.array((214, 220, 224) if snow else (52, 78, 40), float)
    noise = rng.normal(0, 1, (S // 16, S // 16))
    noise = np.asarray(Image.fromarray(((noise + 3) * 40).clip(0, 255).astype(np.uint8)).resize((S, S), Image.BICUBIC), float) / 255
    img = np.dstack([base[i] * (0.8 + 0.4 * noise) for i in range(3)])
    im = Image.fromarray(img.clip(0, 255).astype(np.uint8), 'RGB')
    d = ImageDraw.Draw(im)
    grass = (226, 230, 233) if snow else (84, 118, 58)
    # mown grass / verges inside the forest edge
    d.ellipse([g2p(-470, 470)[0], g2p(-470, 470)[1], g2p(470, -470)[0], g2p(470, -470)[1]], fill=grass)
    asphalt, lines = ((92, 94, 97), (150, 152, 156)) if not snow else ((120, 122, 126), (190, 192, 196))
    for lot in LOTS:
        _poly(d, lot, asphalt)
        xs = [p[0] for p in lot]; zs = [p[1] for p in lot]
        for z in np.arange(min(zs) + 20, max(zs) - 10, 60.0):           # driving aisles (rows read as moire at 6 m/texel)
            d.line([g2p(min(xs) + 4, z), g2p(max(xs) - 4, z)], fill=lines, width=3)
        for z in np.arange(min(zs) + 40, max(zs) - 20, 90.0):           # tree islands
            for x in np.arange(min(xs) + 30, max(xs) - 20, 110.0):
                c = g2p(x, z); r = 8 * S / (2 * R_OUT)
                d.ellipse([c[0] - 3 * r, c[1] - r, c[0] + 3 * r, c[1] + r], fill=(60, 92, 44) if not snow else (205, 210, 214))
    pave = (168, 166, 158) if not snow else (196, 196, 198)
    _poly(d, PP_PAVE, pave)
    _poly(d, PLAZA, (196, 190, 176) if not snow else (210, 210, 212))
    # Route 1 (four lanes, dark asphalt, white edge lines)
    pts = [(route1(z), z) for z in np.arange(-R_OUT, R_OUT + 1, 40)]
    for w, col in ((26, (70, 72, 76)), (1.0, (230, 220, 120))):
        d.line([g2p(x, z) for x, z in pts], fill=col, width=max(1, int(w * S / (2 * R_OUT))))
    # ring road round the stadium + practice fields
    fp = footprint()
    ring = [((fp[k] + 14) * math.sin(-math.pi + 2 * math.pi * k / len(fp)), (fp[k] + 14) * math.cos(-math.pi + 2 * math.pi * k / len(fp)))
            for k in range(len(fp))]
    d.line([g2p(x, z) for x, z in ring + ring[:1]], fill=(78, 80, 84), width=int(9 * S / (2 * R_OUT)))
    for cx, cz, hw, hl in FIELDS:
        _poly(d, [(cx - hw, cz - hl), (cx + hw, cz - hl), (cx + hw, cz + hl), (cx - hw, cz + hl)],
              (60, 132, 52) if not snow else (234, 236, 238))
        for zz in np.arange(cz - hl + 9, cz + hl - 8, 9.0):
            d.line([g2p(cx - hw + 1, zz), g2p(cx + hw - 1, zz)], fill=(220, 228, 220), width=1)
    # building footprints (under the boxes)
    for st, cx, cz, hx, hz, h in BUILDINGS:
        _poly(d, [(cx - hx, cz - hz), (cx + hx, cz - hz), (cx + hx, cz + hz), (cx - hx, cz + hz)], (120, 120, 118))
    im = im.filter(ImageFilter.GaussianBlur(0.8))
    return im.resize((256, 256), Image.LANCZOS)


def atlas(variant):
    """facade / roof atlas 256^2: 4 x 4 tiles of 64 px."""
    night = variant == 'night'
    A = Image.new('RGB', (256, 256), (128, 128, 128))
    d = ImageDraw.Draw(A)
    rng = np.random.default_rng(11)
    lit = (255, 212, 140)

    def tile(name):
        u0, v0, u1, v1 = tile_uv(name)
        return int(u0 * 256) - 2, int(v0 * 256) - 2

    def windows(x0, y0, wall, win, rows, cols, top=6, bottom=6, wfrac=0.6):
        d.rectangle([x0, y0, x0 + 63, y0 + 63], fill=wall)
        hh = (64 - top - bottom) / rows; ww = 64 / cols
        for r in range(rows):
            for c in range(cols):
                on = night and rng.random() < 0.55
                d.rectangle([x0 + c * ww + ww * (1 - wfrac) / 2, y0 + top + r * hh + hh * 0.2,
                             x0 + c * ww + ww * (1 + wfrac) / 2, y0 + top + r * hh + hh * 0.8], fill=lit if on else win)

    x, y = tile('retail_a'); windows(x, y, (206, 188, 156), (44, 50, 58), 1, 4, top=30, bottom=4, wfrac=0.8)
    d.rectangle([x, y, x + 63, y + 6], fill=(150, 132, 104))                         # cornice
    x, y = tile('retail_b'); windows(x, y, (150, 74, 56), (40, 46, 54), 2, 5, top=8, bottom=6)
    x, y = tile('hotel'); windows(x, y, (196, 196, 190), (58, 70, 86), 8, 6, top=4, bottom=4)
    x, y = tile('hall'); windows(x, y, (112, 120, 128), (70, 96, 120), 3, 3, top=6, bottom=6, wfrac=0.9)
    x, y = tile('bass'); windows(x, y, (122, 92, 60), (38, 40, 42), 1, 3, top=34, bottom=4, wfrac=0.7)
    d.rectangle([x, y, x + 63, y + 8], fill=(46, 84, 52))
    x, y = tile('bubble'); d.rectangle([x, y, x + 63, y + 63], fill=(236, 238, 240))
    for k in range(0, 64, 8):
        d.line([x + k, y, x + k, y + 63], fill=(214, 218, 222))
    x, y = tile('tank'); d.rectangle([x, y, x + 63, y + 63], fill=(196, 206, 214))
    x, y = tile('roof'); d.rectangle([x, y, x + 63, y + 63], fill=(150, 150, 148))
    x, y = tile('roof_green'); d.rectangle([x, y, x + 63, y + 63], fill=(64, 104, 70))
    x, y = tile('roof_white'); d.rectangle([x, y, x + 63, y + 63], fill=(240, 242, 244))
    if variant == 'snow':
        for nm in ('roof', 'roof_green'):
            x, y = tile(nm); d.rectangle([x, y, x + 63, y + 63], fill=(236, 238, 240))
    if night:                                    # dark facades, lit windows kept
        a = np.asarray(A, float)
        litm = (np.abs(a - np.array(lit)).sum(-1) < 12)
        a = np.where(litm[..., None], a, a * 0.28)
        A = Image.fromarray(a.clip(0, 255).astype(np.uint8))
    return A


# ---- build -------------------------------------------------------------------------------------------------------
def lum(im):
    a = np.asarray(im.convert('RGBA'), float); m = a[..., 3] > 128
    return (a[m][:, :3] @ [0.299, 0.587, 0.114]).mean()


def build_part(variant, scan=Path('/tmp/gs/scan')):
    _, _, row = PKGS[variant]
    d0 = (scan / f'outer_{row:04d}' / 'exterior.SCNE.part0.bin').read_bytes()
    v0 = (scan / f'outer_{row:04d}' / 'exterior.SCNE.part1.bin').read_bytes()
    mt = mat_tex(d0)
    M = geometry()
    P = np.array(M.P) * 100.0
    mesh = NewMesh(positions=P, groups=[(m, np.array(t)) for m, t in M.runs], normals=np.array(M.N),
                   uv0=np.array(M.UV, float), uv1=np.tile([0.0, 1.0], (len(P), 1)))
    sp = ScenePart(d0)
    ni = sp.node_by_name(NODE)
    sp.release_nodes([ni])
    comps = sp.mesh_components(ni)
    a0 = min(a for a, l in comps); a1 = max(a + l for a, l in comps)
    sp.free = [[a0, a1]]
    sp.buf[a0:a1] = bytes(a1 - a0)
    rep = sp.replace_node_mesh(ni, mesh)
    assert not rep['appended'], rep
    data = sp.data()
    assert len(data) == len(d0) or all(b == 0 for b in data[len(d0):]), 'part grew'
    d1 = bytes(data[:len(d0)])
    tex = lambda m: mt[m][0][0]
    orig = lambda t: tp.decode(v0, d0, t)
    g = ground(variant)
    kg = float(np.clip(lum(orig(tex(M_GROUND))) / lum(g), 0.75, 1.15)) if variant != 'snow' else 1.0
    if variant == 'night':
        kg = float(np.clip(lum(orig(tex(M_GROUND))) / lum(g), 0.3, 1.0))
    a = np.asarray(g.convert('RGB'), float) * kg
    g = Image.fromarray(a.clip(0, 255).astype(np.uint8)).convert('RGBA')
    v1, _ = tp.write_texture(v0, d0, tex(M_GROUND), g)
    v1, _ = tp.write_texture(v1, d0, tex(M_BLD), atlas(variant).convert('RGBA'))
    assert len(v1) == len(v0) and len(d1) == len(d0)
    stats = {'variant': variant, 'vertices': len(M.P), 'runs': [(m, len(t)) for m, t in M.runs], 'written': rep,
             'ground_k': round(kg, 2)}
    return d1, v1, stats


def build_packages(index_0a: Path):
    import apf_pkg_build as B
    out = []
    real = B.name_id
    for variant, (name, nid, row) in PKGS.items():
        d1, v1, st = build_part(variant)
        B.name_id = lambda _n, nid=nid: nid
        try:
            sw = {('exterior', 'SCNE', 0): d1, ('exterior', 'SCNE', 1): v1}
            pkg, rep = B.build_package(index_0a, name, sw)
            B.verify_package(pkg, index_0a, name, sw)
        finally:
            B.name_id = real
        out.append((variant, name, pkg, rep, st))
    return out


if __name__ == '__main__':
    M = geometry()
    print('vertices', len(M.P), 'runs', [(m, len(t)) for m, t in M.runs])
