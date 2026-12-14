"""Federal Financial Stadium (stadium_federals_{day,afternoon,night}.iff) as Gillette's donor.

All three scenes carry the SAME stadium.SCNE (part0 sha 2edffeec..., part1 b4ff549f...) and crowd; only the StdS,
aovis / radiance maps differ.  Material numbers below are Federals' own (tools: /tmp/gs/matsurvey.py).
"""
from pathlib import Path
import os

SCAN = Path(os.environ.get('GS_SCAN', '/tmp/gs/scan'))
OUTERS = {'day': 'stadium_federals_day.iff', 'afternoon': 'stadium_federals_afternoon.iff',
          'night': 'stadium_federals_night.iff'}
SCAN_ROWS = {'day': '0445', 'afternoon': '1001', 'night': '1430'}
SOURCE = SCAN / 'outer_0445' / 'stadium.SCNE.part0.bin'
BLOCK1 = SCAN / 'outer_0445' / 'stadium.SCNE.part1.bin'

# nodes we never write (lights, glow sprites, screens + live digits, effects)
KEEP_PREFIX = ('tdfx_', 'fireworks_test_', 'emitter_', 'pPlane')
KEEP = {'|lights', 'lights12', 'polySurface17854', 'polySurface17856'}          # glow sprites: moved onto the trusses by gillette_glows (GS3)
# GS3: Federals' lamp-panel geometry (ring at y 56, capitol bank) would float once the glows move: hidden
LAMP_PANELS = {'light_banks', 'lightbank_on_capitol'}
# Federals' two small north boards (frames + live digits) would float 59 m up behind Gillette's board: hidden in GS1
# (GS2: put the live digits on our boards, as Soldier SF61 did).  roofnlight05_speakers (a ring of roof hardware
# at y 55) is ordinary fillable geometry and empties like the rest.
SMALL_BOARDS = {'jumbotron_small', 'jumbotron_small1', 'jumbotron_back'}
# GS4b: Federals' two scoreboards with the game's live digits (materials 103-116 on texture 141; face = material 94,
# texture 126: HOME / AWAY / DN / YDS / QTR / BALL ON) are moved rigidly onto Gillette's two club scoreboards;
# their sponsor-ad draws (materials 101, 102) are hidden by indices.
BOARD_MOVES = {'polySurface17854': 'club_board_s', 'polySurface17856': 'club_board_n'}   # GS15: back on the club boards
BOARD_FACE_MAT = 94
HIDE_DRAW_MATS = {'polySurface17854': {101, 102}, 'polySurface17856': {101, 102}}
# skinned / animated nodes: every index -> the draw's first vertex (nothing drawn), vertices untouched (SF53)
HIDE_INDEX_NODES = {'rails2', 'speakers', '|signage', 'drape1', 'drape2', 'drape3', 'drape4',
                    'flag_01', 'flag_02', 'flag_03', 'flag_04', 'flag_05', 'flag_06', 'flag_07',
                    'flag_template_flag_anim_03'} | SMALL_BOARDS | LAMP_PANELS

# game-drawn video screens: jumbotron_k section + jumboMarker shape (README hard rule 3).  Federals: 0 / 1 on the
# two small north boards (x -44 / +44, y 59, z 131), 2 at the south end (y 28, z -118).
JUMBO = [  # (section k, marker shape, target key in the model's screen dict; 'hide' = 100 km under the field)
    # GS22 (user: the north video is off at night; k1 / k2 play at night, k0 did not): swap k0 and k1
    (0, 'jumboMarker_03Shape', 'hide'),            # GS49: the west-suite video board is gone (user)
    (1, 'jumboMarker_02Shape', 'north_centre'),
    (2, 'jumboMarker_01Shape', 'south'),
]

# (group, model part keys, donor materials whose draws may receive it).  Material sets are disjoint so each
# material carries one tint.  All listed materials are opaque with a 0x00011d02 tint.
GROUPS = [
    ('seat_navy', ['seat_navy'], [88, 89]),
    ('seat_red', ['seat_red'], [56]),
    ('slope', ['slope'], [41, 24]),
    ('ribbon', ['ribbon'], [54, 26]),      # GS9: flat navy panels on the old wall materials
    ('glass', ['glass', 'lantern'], [59]),        # GS31: one material, world-UV window pattern on tex 75
    ('dark', ['dark'], [75, 68]),          # GS4b: 94 is the moved scoreboard's face -- keep its own tint
    ('white', ['white', 'lighthouse'], [65, 66, 33]),
    ('lamps', ['lamps'], [100]),
    ('steel', ['steel'], [79, 31, 93, 83]),
    ('concrete', ['concrete'], [23, 61, 21, 22, 25]),
    ('ivy', ['ivy'], [58]),                # GS44: ivy walls beside the north gateway (unused concrete material)
    # GS5: the user's art on textured quads (model UVs, donor tint 1.0 kept); textures written by gillette_art
    ('art_banner', ['art_banner'], [62]),
    ('art_gillette', ['art_gillette'], [36]),
    ('art_stadium', ['art_stadium'], [37]),
    ('art_led', ['led'], [53, 87]),        # GS8: LED ribbon boards, our team-colour graphics, tiling UVs
    ('art_wall', ['wallart'], [27, 73]),   # GS36: the 256x256 texture first (sharper)   # GS9: field-wall wraps (tex 95 / 17)
    ('art_ads', ['art_ads'], [72]),        # GS9: north sponsor strip from the user's photo (tex 93)
    ('art_toyota', ['art_toyota'], [45]),  # GS9: bridge sign from the user's photo (tex 52)
    ('art_board', ['art_board'], [28]),    # GS10: north board side panels from the user's photos (tex 19)
    ('art_encore', ['art_encore'], [35]),  # GS48: Encore name band + screen ad from the user's photo (tex 34)
]
ART_GROUPS = {'art_banner', 'art_gillette', 'art_stadium', 'art_led', 'art_wall', 'art_ads', 'art_toyota', 'art_board', 'art_encore'}   # GS6: art_glass (tex 34) dropped
ART_TEX = {80: 62, 35: 36, 38: 37}           # atlas texture -> its only material
FLAT_NORMAL = [36, 39, 65, 94, 53, 96, 18]                            # + tex 65: mat 53's normal map (only user)                                # DXN normal maps of mats 36 / 37 (statue) -> flat
FLAT_8BIT = {37: 48, 40: 48}                          # their 8-bit maps (statue shading) -> uniform
FIRST_SEAT_NODE = 27          # luxbox_seats (node 27) and seats (node 40) hold the seat draws

HEX = {'slope': '#b9b4a8', 'concrete': '#bdb8ad', 'glass': '#34404e', 'ivy': '#3f5a2a', 'dark': '#14171b', 'ribbon': '#1a2440',
       'white': '#ecebe6', 'wall': '#1b2a4a', 'steel': '#8c949a', 'lamps': '#f4f1e2'}
# seat tints on the cushion texel (Federals' own navy seats are (0.001, 0.007, 0.074); Soldier's red 0.32/0.035/0.03)
SEAT_TINT = {'seat_navy': (0.028, 0.070, 0.300), 'seat_red': (0.38, 0.04, 0.035)}   # GS35: royal-blue seats (virtual venue)
K_GAIN = 0.65          # README section 4: linear colour -> tint, calibrated on a 150-grey texel
GAIN_OVERRIDE = {'lamps': 0.85}          # README section 6: lamp gain > 1 blooms by day (GS3: per-scene)

# one fully lit stadium_aovis texel (day + afternoon: sky 255, sun 255) -- black in the night radiance map,
# which GS1 paints (night_patch) the way Cleveland WM73 did
LIT_TEXEL = (727, 86)
LIT_UV = ((LIT_TEXEL[0] + 0.5) / 2048.0, (LIT_TEXEL[1] + 0.5) / 1024.0)
NIGHT_PATCH = (LIT_TEXEL[0], LIT_TEXEL[1], 10, (72, 66, 58))     # x, y, half size, RGB (Cleveland's stands value)

# GS3b: Federals' steam puffs (4 emitters at x +-81..84, y 27 -- now behind Gillette's suite facades): their hierarchy
# position (vector_a / vector_b) goes 1 km under the field, as Cleveland WM79 did for Landmark's
STEAM_EMITTERS = ('emitter_steamA01', 'emitter_steamA02', 'emitter_steamA03', 'emitter_steamB01')
STEAM_HIDE_Y = -100000.0
# GS3b screen-size calibration: each jumbotron record carries a 5th value (x, y, 1) after POSITION / forward / UP /
# RIGHT (hash 0x1b12e734, unnamed).  Federals: north screens (121.0, 83.2), south (105.7, 119.9); its effect on the
# drawn screen is not pinned down, so GS3b scales one axis per north screen: k0 x 2 (x only), k1 x 2 (y only),
# south unchanged.  Compare their in-game size with GS3's screenshots.
JUMBO_SIZE_SCALE = {}
# GS4 (from the GS3b test, user screenshot 2026-10-15): the 5th jumbotron value is (width, height) in game units,
# linear and independent per axis; on the north board ~0.135 m per unit both ways (screen 241.9 x 83.2 measured
# ~33 x 11.3 m against the 18.3 m board).  North centre video: 30 x 17 m (~16:9) = (224, 126).  South keeps its
# width; height x 0.95 so it sits inside the 12.65 m board.
JUMBO_SIZE = {0: (224.0, 126.0), 1: (28.8, 19.8)}     # GS4b: k1 at the donor board's own scale (x 0.2385)
JUMBO_SIZE_SCALE = {2: (1.0, 0.95)}
# GS4c (user screenshots 2026-10-16): north video measured ~93% of the 18.3 m board height -> 0.135 m/unit holds;
# grow it to 32 x 17.95 m (237 x 133) inside a 33 m black screen.  South video measured ~0.50 x 50 m wide and
# ~0.93 x 12.65 m tall at (105.7, 113.9): 0.238 m/unit across, 0.1036 m/unit up.  Target 24.6 x 12.0 m in a
# 26 m black screen -> (103.4, 115.8).
JUMBO_SIZE = {0: (28.8, 19.8), 1: (237.0, 133.0), 2: (103.4, 115.8)}   # GS22: k0 / k1 swapped
JUMBO_SIZE[2] = (201.0, 135.0)   # GS41: south video spans the whole 48 x 14 m board (0.238 / 0.1036 m per unit)
JUMBO_SIZE_SCALE = {}
# screens facing straight out of a flat board face: (forward, right) in the model frame (up is +y)
JUMBO_FACING = {'north_centre': ((0.0, 0.0, -1.0), (-1.0, 0.0, 0.0)),
                'club_board_n_screen': ((-1.0, 0.0, 0.0), (0.0, 0.0, 1.0))}
JUMBO_HIDE = (0.0, -1.0e7, 0.0)          # cm, past the far clip (Tampa TG13)

# GS9: per-time-of-day lighting (gillette_shade): per-vertex sun / sky / flood texels, StdS sun, ground shadows
SHADE = True

# GS22 (user night shots: the suite glass reads as flat bright grey): night-only tint scale per group
NIGHT_TINT_SCALE = {}
NIGHT_HEX = {'glass': '#d8cfb8'}     # GS30: suite / corner glass glows warm white at night (night photos)

GLASS_TEX = 75                       # GS31: painted window pattern (8-bit), sampled with world-space UVs
DUSK_HEX = {'glass': '#b5a88e', 'lamps': '#fff6e0'}   # GS31: afternoon = lights coming on (lit suites, lamps)
JUMBO_SIZE[1] = (237.0, 133.0)   # GS71: back to the GS61 value (video stopped showing after GS62 changed it to 116)
# was: JUMBO_SIZE[1] = (237.0, 116.0)   # GS62: north board now 17.5 m tall (calibrated photos) -- video ~15.7 m
JUMBO_SIZE[2] = (200.0, 153.0)   # GS97 (user: edges penetrate the corner stands) -- 46 m wide, ends inside the stands' ends at |x| 24
# was: JUMBO_SIZE[2] = (211.0, 153.0)   # GS95: 0.23 m / 0.119 m per unit measured in GS94 -> 48.5 x 18.2 m, just inside the 49 x 18 black panel (left edge was hidden behind the corner)
# was: JUMBO_SIZE[2] = (222.0, 160.0)   # GS94: GS93 grew less than expected (~47.6 m wide) -- push past the 49 m panel
# was: JUMBO_SIZE[2] = (211.0, 156.0)   # GS90 (user screenshot): video measured ~47 x 15.8 m inside the 49 x 18 m black panel -> overfill it slightly
JUMBO_SIZE[1] = (237.0, 132.0)   # GS76: width value had no visible effect in game; back to the known-good one
# JUMBO_SIZE[1] = (334.0, 132.0)   # GS74 (user: video does not fill the screen -- it filled ~71 % of its width)
