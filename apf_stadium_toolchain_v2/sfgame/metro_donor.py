"""SF39: Metro Stadium (scenes 248 day / 1104 afternoon / 543 night, one shared stadium SCNE) as the donor.

Groups: (group, part keys, donor materials whose draws may receive it, allowed nodes or None).
Seats: Metro has two seat materials (59: tiers 0-2 + camera booth, 62: tier 3) on one grey cushion
texture (42), so colour comes from the material tint.  For a third colour, the tier-2 seat draw is
pointed at material 75 (same shader b9954b2e, texture 23 has a big white panel) -- the only change to a
draw record, and an experiment.
"""
import sys, struct
import numpy as np
from PIL import Image
sys.path.insert(0, '/home/claude/tc/apf_stadium_toolchain')
import extmat

SCAN = '/mnt/user-data/uploads/APF Stadiums/Stadium Kit/scan'
SOURCE = f'{SCAN}/outer_0248/stadium.SCNE.part0.bin'
BLOCK1 = f'{SCAN}/outer_0248/stadium.SCNE.part1.bin'
TEXDIR = '/home/claude/d248/tex'
OUTERS = {'day': '0248', 'afternoon': '1104', 'night': '0543'}

import os
SAFE = os.environ.get('SF_SAFE') == '1'            # fallback build: no draw-record change (gold seats come out blue)
RETARGET = [] if SAFE else [('level2seats_group', 0, 59, 75)]     # (node, draw, old material, new material)
# SF70 (user: "draw the concrete first and have the seats always drawn last"): the seat texture is cut out round
# each seat, so whatever is behind a seat must be drawn BEFORE the seat nodes (13-16) or the cut-outs show the
# background.  Metro's slope material 73 only had draws in foodcourt001 (node 17, after the seats); level1stands'
# big concrete draw (node 10) becomes material 73 so the seating slope is drawn before the seats, and the writer
# prefers draws in nodes before the seats for every non-seat group (concrete fits there entirely).
RETARGET += [] if SAFE else [('level1stands', 1, 14, 73)]
SEAT_NODES = ['level0seats_group', 'level1seats_group', 'level2seats_group', 'level3seats_group']
# SF44: material 75 gets material 59's whole 416-byte payload (seat texture 42, its alpha-test state),
# so the gold seats draw the same cushion texture as blue and red; only its tint differs afterwards.
# SF45 (user: "a lot of see through looks"): five materials we fill are alpha-tested Metro railings / windows /
# bulbs (tex 13 railing, 64 railing, 31 chain-link, 46 window glass, 29 bulbs).  Tiled over the pavilions and
# colonnade they showed as see-through bars.  Each gets the whole payload of an opaque material with the same
# shader and length (alpha state 2 / 0 / 0x00010001 instead of 0 / 1 / 0x00010706, opaque texture); the tint
# is written afterwards.  None of them is used by a kept node.
# SF63: limestone (19) takes material 41's whole payload instead (opaque, texture 24 = our ashlar painting; 41 is
# Metro's unused roof_canopy material, the only user of texture 24); the glass (61) keeps its own window texture
# (STATE_COPY below) because texture 7 is now the fluted column painting.
OPAQUE_COPY = [(41, 19)]    # limestone: railing tex13 -> tex24 (ashlar, limestone_texture.py)
# SF72: roof tiles (47) keep their own texture 31 (only user) -- now our terracotta painting -- with building 49's
# opaque state (STATE_COPY below); before, 47 took 49's whole payload and showed one flat texel of tex 33.
# SF48: material 45 keeps its own alpha-tested payload again: its texture (tex 29) now holds our floodlight
# painting (tower_lamp_texture.py) with real UVs, so the cut-outs between the lamps are wanted.
# SF60 (user photo): silver light poles + tower heads get two free materials with a steel payload of the same
# shader and length: 55 (level1stands draw 0, 708 vertices) <- steel 67, 18 (warning_track draw 5, 420) <- steel 58.
POLE_COPY = [(67, 55)]
# SF65: skybox interiors -- material 18 takes 79's whole payload (opaque, texture 74 = lux_texture.py painting;
# 79 is Metro's unused score-ribbon material, the only user of texture 74)
LUX_COPY = [(79, 18)]
MAT_COPY = ([] if SAFE else [(59, 75)]) + OPAQUE_COPY + [(45, 44)] + POLE_COPY + LUX_COPY   # SF50: 44 = a second lamp-texture material   # (from, to); 75 was only used by speakers_ring (emptied)
# SF47: (from, to, offsets kept from `to`): copy the payload but keep the target's own texture references, so it
# turns opaque while keeping its own texture slot.  Material 73 (railing tex 64, only user of tex 64) becomes the
# seating slope with our step texture painted over tex 64.
STATE_COPY = [(72, 73, (0x1c4, 0x1d8)),
              # SF65: the skybox glass (61) is Metro's own again -- see-through window glass (texture 46) -- now
              # that there are rooms behind it (SF45 had made it opaque because there was nothing behind it)
              # SF63: frieze -- 14's opaque state, its own texture 10 (our frieze painting) at 0x1c4/0x1d8
              (14, 17, (0x1c4, 0x1d8)),
              (49, 47, (0x1c4, 0x1d8))]     # SF72: roof tiles, texture 31 = roof_texture.py
# SF64 (user: "the seat textures are causing the stands to be transparent"): the surfaces we lay down kept the
# normal map (DXN) of the material they came from -- the slope (73) a railing's (tex 65), the limestone (19, from
# 41) a roof canopy's (tex 25), the frieze (17) the warning track's (tex 11), the column shafts (16) Metro's old
# limestone (tex 8).  Mapped over our UVs those bumps lit the step surface between the seats in pink / blue / cream
# bands that changed row by row and read as seeing through the stands.  Each now uses concrete's own, mild normal
# map (tex 3, as Metro's concrete 14 / 43 / 48 do): (material, payload offset of the normal-map ref, texture).
# SF80 (user close-up: "the steps are looking grainy"): concrete's normal map (tex 3) is a strong rough-concrete
# bump (DXN, both channels std ~60); over the slope's UVs (30 m per repeat along the rows, 4 rows down) it lit the
# treads and aisle steps in a speckle.  The slope now points at tex 65 (Metro's railing normal map, no other user
# since SF64), which build_sf repaints perfectly flat (FLAT_NORMAL_TEX): the step texture alone draws the steps.
FLAT_NORMAL_TEX = 65
NORMAL_SET = [(73, 0x1d8, FLAT_NORMAL_TEX), (19, 0x1d8, 3), (17, 0x1d8, 3), (16, 0x234, 3), (47, 0x1d8, 3)]
FOODCOURT = True                                   # fill foodcourt001 (hierarchy of 4 identity groups, no skinning)

KEEP = {'flag_01', 'flag_02', 'flag_03', 'flag_04', 'flag_05', 'lightbank_lensflare_group'} | \
       {f'tdfx_sparkler0{k}' for k in range(1, 10)} | {f'tdfx_sparkler0{k}' for k in range(10, 19)} | \
       {f'tdfx_fireworks0{k}' for k in range(5, 10)} | {f'tdfx_fireworks0{k}' for k in range(10, 19)} | \
       {f'fireworks_test_tdfx_fireworks0{k}' for k in range(1, 5)}
GLOW_NODE = 'lightbank_lensflare_group'
# SF53 (user): hide Metro's animated flags (they were on Metro's roof and float above Soldier's north stands).
# They are skinned to flapping joints, so their vertices stay as they are; every index of their draws points at
# the draw's first vertex instead, so all triangles are degenerate and nothing is drawn.
HIDE_INDEX_NODES = {f'flag_0{k}' for k in range(1, 6)}
LIGHTBANK_BANKS = None      # filled by the writer: 4 marker banks

GROUPS = [
    ('seat_red', ['seat_red'], [62], None),
] + ([('seat_blue', ['seat_blue', 'seat_yellow'], [59], None)] if SAFE else [
    ('seat_yellow', ['seat_yellow'], [75], ['level2seats_group']),
    ('seat_blue', ['seat_blue'], [59], ['level0seats_group', 'level1seats_group'])]) + [   # SF70: not booth_camera001 (node 11, before luxbox_facade)
    ('ads', ['adboard'], [39], None),
    ('lux_glass', ['lux_glass'], [61], None),     # SF65: Metro's skybox glass (see-through), model UVs, Metro's tint
    ('lux_room', ['lux_room'], [18, 79], None),   # SF65: painted back walls of the skybox rooms (texture 74)
    ('sign', ['sign'], [57], None),
    ('roof_tile', ['roof_tile'], [47], None),
    ('tower_lamps', ['tower_lamps'], [45, 44], None),   # SF48/SF50: tower + attic floodlights (lamp texture); 44 gets 45's payload
    ('lamps', ['lamps'], [53], None),
    ('grass', ['grass'], [52], None),
    ('wall', ['wall'], [51, 52], None),     # SF54: 52 (empty grass, same tex 4) gives the taller pads more index room
    ('dark', ['dark'], [56], None),
    ('building', ['building'], [49], None),
    ('concrete', ['concrete'], [14, 48, 43], None),
    ('col_shaft', ['col_shaft'], [16], None),      # SF63: fluted shafts (texture 7 = limestone_texture.fluted)
    ('frieze', ['frieze'], [17], None),            # SF63: triglyph + wreath frieze (texture 10)
    ('limestone', ['limestone'], [19], None),      # SF63: ashlar (texture 24 via 41's payload)
    ('slope', ['slope'], [73], None),          # SF47: seating slope with the step texture
    ('pole', ['pole'], [55], None),
    # SF61: Metro's own scoreboard panels on Soldier's board (material 24 = HOME/AWAY tex 21, 23 = DOWN...clock tex 19;
    # their only draws are in jumbotronB_group_north), donor tints kept; the live digits are placed by the writer.
    ('sb_homeaway', ['sb_homeaway'], [24], ['jumbotronB_group_north']),
    ('sb_clock', ['sb_clock'], [23], ['jumbotronB_group_north']),        # SF60: galvanised silver poles and tower heads
    ('steel', ['steel'], [46, 63, 64, 65, 66, 67, 74, 58, 72, 70, 71, 68, 69], None),
]

# colours (model palette, sRGB hex); seats use the Landmark-calibrated tints directly
HEX = {'lux_room': '#ece2d0', 'lux_glass': '#ffffff', 'concrete': '#c9c3b5', 'limestone': '#e2dccd', 'col_shaft': '#e2dccd', 'frieze': '#e2dccd', 'steel': '#6f7a80', 'pole': '#c3c8cc', 'dark': '#26292b', 'glass': '#2f4a52',
       'wall': '#1e3a70', 'grass': '#3f7a32', 'building': '#d8d2c4', 'roof_tile': '#b0502c', 'sign': '#16244a',
       'lamps': '#fff6d8', 'ads': '#ffffff', 'slope': '#c9c3b5', 'tower_lamps': '#fff6d8'}
SEAT_TINT = {'seat_blue': (0.03, 0.10, 0.30), 'seat_red': (0.32, 0.035, 0.03), 'seat_yellow': (0.40, 0.29, 0.05)}
K_GAIN = 0.65            # linear colour -> tint (Cleveland concrete: #c9c3b5-ish -> 0.38)
GAIN_OVERRIDE = {'lamps': 2.2, 'ads': 0.55, 'tower_lamps': 2.2}
WORLD_UV_GROUPS = {'concrete', 'limestone', 'building'}     # keep the texture's grain (world-projected UVs)
ADS_UV = {'ads'}                                            # per-board atlas UVs from the model
DONOR_TINT_GROUPS = {'sb_homeaway', 'sb_clock', 'lux_glass', 'ads'}     # SF71: ads at Metro's tint 1.0 (was dimmed to 0.33)
_DTG_NOTE = None     # SF61: Metro's panel textures shown as Metro shows them
# SF61: the game's live scoreboard digits (one 8-vertex draw each in jumbotronB_group_north: a quad on each end
# board; the game sets each material's texture offset to show the digit).  Metro's map, read from where each quad
# sits on Metro's panels: HOME 25 26, AWAY 27 28, DOWN 29, TO GO 30 31, BALL ON 32 33, QTR 34, clock 35 36 : 37 21.
DIGIT_NODE = 'jumbotronB_group_north'
DIGIT_MATS = (25, 26, 27, 28, 29, 30, 31, 32, 33, 34, 35, 36, 37, 21)
SEAT_UV_GROUPS = {'seat_blue', 'seat_red', 'seat_yellow'}   # SF44: the model's per-seat UVs (back + cushion per 50 cm)
# SF46: the field wall shows our own painted pad texture (pad_texture.py), written over Metro texture 4 in the
# stadium's texture block.  Texture 4 (plain grey concrete, DXT1 512^2) is only used by materials 15
# (warning_track, emptied), 51 (Metro's stand-front wall = our pads) and 52 (grass, empty since SF43).
PAD_TEX = 4
PAD_UV_GROUPS = {'roof_tile', 'wall', 'slope', 'tower_lamps', 'sb_homeaway', 'sb_clock', 'col_shaft', 'frieze', 'lux_glass', 'lux_room'}       # groups that keep the model's own UVs on our painted textures
LAMP_TEX = 29                           # SF48: floodlight texture over Metro tex 29 (bulbs, only material 45)
STEP_TEX = 64                           # SF47: step texture over Metro tex 64 (railing, only material 73 used it)

d0 = open(SOURCE, 'rb').read()
MAT_TEX = extmat.mat_tex(d0)


def diffuse_tex(mat, effective=True):
    """Diffuse texture of `mat`; effective=True follows MAT_COPY (the copied payload brings its texture)."""
    if effective:
        for a, b in MAT_COPY:
            if b == mat:
                mat = a
                break
    return sorted(MAT_TEX[mat], key=lambda t: t[1])[0][0] if MAT_TEX.get(mat) else None


_ALPHA = {}


def tex_has_alpha(t):
    if t is None:
        return False
    if t not in _ALPHA:
        a = np.asarray(Image.open(f'{TEXDIR}/t{t:02d}.png').convert('RGBA'))[..., 3]
        _ALPHA[t] = bool(np.mean(a < 250) > 0.01)
    return _ALPHA[t]


def world_uv_ok(mat):
    """Tiled (world / atlas) UVs only on opaque textures; otherwise the cut-outs show as holes."""
    return not tex_has_alpha(diffuse_tex(mat))


def srgb_lin(h):
    c = np.array([int(h[i:i + 2], 16) for i in (1, 3, 5)]) / 255.0
    return np.where(c <= 0.04045, c / 12.92, ((c + 0.055) / 1.055) ** 2.4)


def flat_texel(tex, want=None, block=None):
    """(u, v, rgb) of the flattest, opaque, mid-bright block in texture `tex` (centre of the block)."""
    im = np.asarray(Image.open(f'{TEXDIR}/t{tex:02d}.png').convert('RGBA')).astype(float)
    H, W = im.shape[:2]
    b = block or max(4, min(W, H) // 8)
    best = None
    for y in range(0, H - b + 1, max(1, b // 2)):
        for x in range(0, W - b + 1, max(1, b // 2)):
            blk = im[y:y + b, x:x + b]
            if blk[..., 3].min() < 250:
                continue
            if want == 'bright' and blk[..., :3].mean() < 200:
                continue
            lum = blk[..., :3].mean(2)
            m = lum.mean()
            sat = (blk[..., :3].max(2) - blk[..., :3].min(2)).mean()
            target = 200.0 if want == 'bright' else 150.0
            score = lum.std() * 2 + sat * 0.5 + abs(m - target) * 0.15
            if best is None or score < best[0]:
                best = (score, x, y, blk[..., :3].reshape(-1, 3).mean(0))
    if best is None:            # no opaque block: take the brightest pixel's block anyway
        return (0.5, 0.5, np.array([128.0, 128.0, 128.0]))
    _, x, y, rgb = best
    return ((x + b / 2) / W, (y + b / 2) / H, rgb)


SEAT_UV = None


def painted():
    """{texture: painter()} for every Metro texture we repaint (the tint is calibrated on our painting)."""
    import pad_texture, step_texture, tower_lamp_texture, limestone_texture as lt
    return {PAD_TEX: pad_texture.paint, STEP_TEX: step_texture.paint, LAMP_TEX: tower_lamp_texture.paint,
            ASHLAR_TEX: lt.ashlar, FLUTE_TEX: lt.fluted, FRIEZE_TEX: lt.frieze, LUX_TEX: __import__('lux_texture').paint,
            ROOF_TEX: __import__('roof_texture').paint}


ASHLAR_TEX, FLUTE_TEX, FRIEZE_TEX = 24, 7, 10     # SF63
LUX_TEX = 74                                       # SF65
ROOF_TEX = 31                                      # SF72


def material_setup():
    """{material: (const_uv, tint rgba)} for every material any group may use."""
    global SEAT_UV
    out = {}
    su, sv, srgb = flat_texel(42, block=8)
    SEAT_UV = (su, sv)
    ref = srgb.mean()                       # seat tints are calibrated on Landmark's cushion texel (same kit)
    for g, keys, mats, nodes in GROUPS:
        for m in mats:
            t = diffuse_tex(m)
            if g.startswith('seat_'):
                if m == 75 and not any(dst == 75 for _, dst in MAT_COPY):
                    u, v, rgb = flat_texel(t, want='bright')
                else:
                    u, v, rgb = su, sv, srgb
                    t = 42
                tint = np.array(SEAT_TINT[g]) * ref / max(rgb.mean(), 1)
            elif g in DONOR_TINT_GROUPS:
                import struct as _st, inplace as _IP
                u, v = 0.5, 0.5
                tint = np.array(_st.unpack_from('>3f', d0, _IP.material_tint_offset(d0, m)))
            elif t in painted():
                u, v = 0.5, 0.5
                im_ = np.asarray(painted()[t]()).astype(float)
                rgb = im_[..., :3][im_[..., 3] > 128].mean(0)
                col = srgb_lin(HEX[g]) * GAIN_OVERRIDE.get(g, K_GAIN)
                tint = col * 150.0 / np.maximum(rgb, 20.0)
            else:
                u, v, rgb = flat_texel(t, want='bright' if g == 'lamps' else None) if t is not None else (0.5, 0.5, np.full(3, 150.0))
                col = srgb_lin(HEX[g]) * GAIN_OVERRIDE.get(g, K_GAIN)
                tint = col * 150.0 / np.maximum(rgb, 20.0)          # neutralise the texel's own colour
            out[m] = ((float(u), float(v)), (float(tint[0]), float(tint[1]), float(tint[2]), 1.0), g, t)
    return out


if __name__ == '__main__':
    for m, (uv, tint, g, t) in material_setup().items():
        print(f'mat {m:3d} tex {t} group {g:12s} uv ({uv[0]:.3f},{uv[1]:.3f}) tint {tuple(round(x, 3) for x in tint)}')
