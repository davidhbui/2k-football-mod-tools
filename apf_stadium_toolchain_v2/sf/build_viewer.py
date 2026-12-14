"""Build the Soldier Field 1993 viewer page (three.js r128) from soldier_model."""
import base64, json, sys
from PIL import Image, ImageDraw
import numpy as np
import soldier_model as sm

TAG = sys.argv[1] if len(sys.argv) > 1 else 'SF1'
OUT = sys.argv[2] if len(sys.argv) > 2 else 'soldier_field_viewer.html'

m = sm.build()
arr = m.arrays()
uvs = m.uv_arrays()
P = sm.P

LABELS = {
    'seat_red': 'Seats, red (west side)',
    'seat_yellow': 'Seats, gold (east side)',
    'seat_blue': 'Seats, blue (north end and south curve)',
    'slope': 'Seating base and aisles: one sloped plane per piece',
    'steps': 'Steps',
    'concrete': 'Concrete (walls, decks, aisles)',
    'bare': 'Walkway along the top of the old north stands',
    'terrace': 'Stepped terrace behind the north stands (risers)',
    'terrace_top': 'Old north stands, empty concrete (sloping down to the ground)',
    'bleacher': 'Corner aluminium bleachers (east)',
    'bleacher_dark': 'Corner bleachers (west, dark)',
    'adboard': 'Ad boards round the top of the stands (1990s-style ads, invented sponsors)',
    'limestone': 'Limestone: colonnades, pavilions, facade (coursed ashlar blocks)',
    'col_shaft': 'Colonnade and pavilion columns (fluted Doric shafts)',
    'frieze': 'Doric frieze: triglyphs and wreath roundels',
    'roof_tile': 'Red tile roofs (pavilions)',
    'glass': 'Windows (Park District building)',
    'lux_glass': 'Skybox glass (see-through, one box per 3.8 m)',
    'lux_room': 'Skybox rooms: painted back walls with fans',
    'dark': 'Tunnel mouths, windows, openings',
    'steel': 'Steel: north-end frame, rails, attic light racks',
    'pole': 'Light poles and tower heads (galvanised silver)',
    'lamps': 'Floodlights',
    'scoreboard': 'Scoreboard and video board',
    'sb_face': 'Scoreboard face',
    'sb_homeaway': 'Scoreboard: message matrix and bottom ad band (SF67 painting)',
    'sb_clock': 'Scoreboard: top ads, clock / DOWN / TO GO / BALL ON column, HOME and GUEST (game: live digits)',
    'sb_case': 'Scoreboard casing',
    'vb_face': 'Video board face',
    'sign': 'Sign bands over the field tunnels',
    'walk': 'Walkway behind the south curve',
    'tower_lamps': 'Floodlights: towers (3 rows of 8; 6 south, 2 north corners, 2 north poles) and colonnade attics (19 a side, rows of 6)',
    'wall': 'Field wall (concrete like the tunnels, 2.1 m tall)',
    'building': 'Park District headquarters (1939)',
    'grass': 'Stadium field inside the wall (not used since SF43)',
    'field': 'Game field: the field and its 6 ft white border (drawn by the game)',
    'field_surround': "Game field: the game's own grass round the field, out past every wall (drawn by the game)",
}
GROUP = {  # layer toggles
    'seat_red': 'seats', 'seat_blue': 'seats', 'seat_yellow': 'seats',
    'lux_glass': 'colonnade', 'lux_room': 'colonnade', 'limestone': 'colonnade', 'col_shaft': 'colonnade', 'frieze': 'colonnade', 'roof_tile': 'colonnade', 'glass': 'colonnade',
    'lamps': 'lights', 'tower_lamps': 'lights', 'pole': 'lights', 'building': 'surround', 'field': 'field', 'field_surround': 'field', 'grass': 'stadiumfield',
}

# SF43: the game's own field grass (field.SCNE E_Outside_grass outline, 16 points, cm -> m) as a fan
LOOP = np.load('/home/claude/tc/apf_stadium_toolchain/field_outer_loop_0055.npy') / 100.0
_v = [(0.0, -0.03, 0.0)] + [(float(x), -0.03, float(z)) for x, z in LOOP]
_i = []
for k in range(len(LOOP)):
    _i += [0, 1 + k, 1 + (k + 1) % len(LOOP)]
arr['field_surround'] = (np.array(_v, np.float32), np.array(_i, np.uint32))
sm.COLORS['field_surround'] = '#4a8a38'

# SF56: Chicago surroundings (chicago_exterior.py): painted ground disk + 1993 buildings, compressed like the game
import chicago_exterior as _cx
_cxp, _cxmeta = _cx.build()
_cxp.pop('band', None)                                            # SF86: skyline band removed (as in the game)
for _k, _p in _cxp.items():
    arr['cx_' + _k] = (_p[0], _p[1])
    if len(_p) > 2:
        uvs['cx_' + _k] = _p[2]
    GROUP['cx_' + _k] = 'chicago'
    sm.COLORS['cx_' + _k] = _cx.STYLE_COLOR.get(_k[2:], '#9aa0a6') if _k.startswith('b_') else ('#c9cdd2' if _k == 'antenna' else '#7a766e')
LABELS['cx_ground'] = 'Chicago surroundings: ground map (lake, harbor, Museum Campus, Grant Park, parking, rail yards, streets), from the stadium wall out to 740 m'
LABELS['cx_b_black'] = 'Chicago: Sears Tower, Hancock, Illinois Center, McCormick Place (black)'
LABELS['cx_b_white'] = 'Chicago: Amoco Building and Meigs terminal (white)'
LABELS['cx_b_marble'] = 'Chicago: Field Museum, Shedd Aquarium, Water Tower Place (marble)'
if 'limestone' in arr:                                                # SF63: world-projected UVs, 4 m per tile
    _v, _i = arr['limestone']; _T = _i.reshape(-1, 3); _N = np.zeros_like(_v)
    _fn = np.cross(_v[_T[:, 1]] - _v[_T[:, 0]], _v[_T[:, 2]] - _v[_T[:, 0]])
    for _c in range(3):
        _N[_T[:, _c]] = _fn
    _ax = np.argmax(np.abs(_N), axis=1)
    uvs['limestone'] = (np.stack([np.where(_ax == 0, _v[:, 2], _v[:, 0]), np.where(_ax == 1, _v[:, 2], -_v[:, 1])], 1) / 4.0).astype(np.float32)
if 'adboard' in arr:                                                  # SF71: 1990s ads, the game's per-board atlas UVs
    sys.path.insert(0, '/home/claude/sfgame')
    import soldier_game as _sg
    _v, _i = arr['adboard']
    uvs['adboard'] = _sg.ad_uv(_v.astype(float), _i.reshape(-1, 3).astype(int)).astype(np.float32)
parts = {}
for k, (v, i) in arr.items():
    idx = i.astype(np.uint16) if len(v) < 65536 else i
    parts[k] = dict(p=base64.b64encode(v.tobytes()).decode(),
                    i=base64.b64encode(idx.tobytes()).decode(),
                    w=2 if idx.dtype == np.uint16 else 4,
                    c=sm.COLORS[k] if k in sm.COLORS else '#888888',
                    v=int(len(v)), g=GROUP.get(k, 'structure'))
for k, u in uvs.items():
    if k == 'wall':                                                   # SF74: the field wall is plain concrete now
        continue
    parts[k]['uv'] = base64.b64encode(u.tobytes()).decode()
if 'wall' in parts:
    parts['wall']['c'] = sm.COLORS.get('concrete', '#c9c3b5')
# SF46: the field wall's pad texture (pad_texture.py, our own painting), coloured, as a small JPEG
import io as _io
sys.path.insert(0, '/home/claude/sfgame')
import pad_texture as _pt
_b = _io.BytesIO(); _pt.paint(sm.COLORS['wall']).convert('RGB').save(_b, 'JPEG', quality=85)
PADTEX = 'data:image/jpeg;base64,' + base64.b64encode(_b.getvalue()).decode()
for k in ('sb_face', 'vb_face'):
    if k in parts:
        parts[k]['c'] = '#ffffff'

dims = [
    ('Field wall to sideline', f"{P['FRONT_X'] - P['FIELD_W'] / 2:.1f} m"),
    ('North front / south front (arc apex)', f"{P['N_FRONT']:.0f} m / {P['FRONT_S']:.0f} m from centre"),
    ('Bowl', f"{P['ROWS']} rows, rim at {P['_YTOP']:.1f} m"),
    ('Rim, sides / south apex / north apex', f"{P['RIM_X']:.0f} / {P['RIM_B'] - P['RIM_CZ']:.0f} / {P['RIM_NCZ'] + P['RIM_NB']:.0f} m from centre"),
    ('Colonnades', f"{P['COL_N']} columns x 2 rows, {P['COL_H']:.0f} m columns, top {P['_LIGHT_Y']:.1f} m"),
    ('Pavilion roof ridge', f"{P['_PAV_TOP']:.1f} m"),
    ('Skyboxes / press box', f"{P['BOX_LEVELS']} levels, {P['BOX_Z1'] - P['BOX_Z0']:.0f} m long, front {P['_BOX_X']:.1f} m from centre, top {P['_BOX_TOP']:.1f} m"),
    ('North end', f"front {P['N_FRONT']:.0f} m, curved back like the south end, same {P['ROWS']} rows"),
    ('Pavilion centres', f"x ±{P['PAV_X']:.0f} m, z {P['PAV_Z'][0]:.0f} and {P['PAV_Z'][1]:.0f} m"),
    ('Old north stands (empty)', f"ground at {P['OLD_Z0']:.1f} m up to {P['_OLD_TOP']:.1f} m at the building front ({P['PD_Z'][0]:.0f} m), ±{P['OLD_X0']:.0f} m wide at the bottom, ±{P['OLD_X']:.0f} m at the top"),
    ('Corner bleachers', f"triangles outside the diagonals, to x ±{P['OLD_X']:.0f} m"),
    ('Park District building', f"{2 * P['PD_X']:.0f} m wide, {P['PD_H']:.0f} m above the plaza, {P['PD_Z'][1] - P['PD_Z'][0]:.0f} m deep"),
    ('Scoreboard', f"{P['SB_W']:.0f} x {P['SB_H']:.0f} m, bottom at {P['SB_Y0']:.1f} m"),
    ('Field tunnels', f"{P['_FIELD_TUNNELS']}, 6.5–7 m wide, 10–11 rows deep"),
    ('Walkway', f"rows {P['CROSS_K']}-{P['CROSS_K'] + P['CROSS_N'] - 1}, right round the stands"),
    ('Tunnels', f"{P['_TUNNELS']} off the walkway, {P['TUN_W']:.1f} m wide x {P['TUN_ROWS']} rows"),
    ('Aisles', f"{P['_AISLES']}, one through each tunnel plus evenly spaced ones between"),
    ('Game field (drawn by the game)', f"field + 6 ft white border, {2 * P['GAME_FIELD'][0]:.2f} x {2 * P['GAME_FIELD'][1]:.2f} m"),
    ('Game field, grass round it', "the game's own grass, x -67 to +75 m, z ±102 m: past every wall, so it fills everything inside the wall"),
    ('Stadium field (ours)', f"only beyond the wall (sides {P['FRONT_X']:.0f} m, north {P['N_FRONT']:.0f} m, south arc {P['FRONT_S']:.0f} m from centre)"),
    ('Seats in the model', f"~{P['_SEATS']:,} (at 50 cm)"),
    ('Vertices (model)', f"{sum(len(v) for k, (v, _) in arr.items() if k not in ('field', 'field_surround')):,}"),
]

data = dict(parts=parts, dims=dims, labels=LABELS,
            sb=dict(w=P['SB_W'], h=P['SB_H']))

html = open('viewer_template.html').read()
data['padtex'] = PADTEX
_b4 = _io.BytesIO(); Image.fromarray(_cx.paint_ground(1024)).save(_b4, 'JPEG', quality=82)
data['cxtex'] = 'data:image/jpeg;base64,' + base64.b64encode(_b4.getvalue()).decode()     # SF56
sys.path.insert(0, '/home/claude/sfgame')
import chicago_tex as _ctx                                          # SF57: the distant skyline / lake band, as in the game
_b5 = _io.BytesIO(); _ctx.band('dry').save(_b5, 'PNG')
data['cxband'] = 'data:image/png;base64,' + base64.b64encode(_b5.getvalue()).decode()
import limestone_texture as _lt                                    # SF63: colonnade limestone (our own paintings)
for _k, _im in (('lsash', _lt.ashlar()), ('lsflute', _lt.fluted()), ('lsfrieze', _lt.frieze())):
    _b7 = _io.BytesIO(); _im.convert('RGB').save(_b7, 'JPEG', quality=85); data[_k] = 'data:image/jpeg;base64,' + base64.b64encode(_b7.getvalue()).decode()
import lux_texture as _lux                                           # SF65: skybox interiors (our painting) + stand-in glass
_b8 = _io.BytesIO(); _lux.paint().convert('RGB').save(_b8, 'JPEG', quality=85); data['luxroom'] = 'data:image/jpeg;base64,' + base64.b64encode(_b8.getvalue()).decode()
import glass_texture as _gt                                           # SF73: the game's own smoked glass painting
_b9 = _io.BytesIO(); _gt.paint().save(_b9, 'PNG'); data['luxglass'] = 'data:image/png;base64,' + base64.b64encode(_b9.getvalue()).decode()
import scoreboard_texture as _sbt                                    # SF67: the board face is our own painting (same as the game)
_sbtex = _sbt.textures()
for _k, _im in (('sbha', _sbtex[21]), ('sbclk', _sbtex[19])):
    _b6 = _io.BytesIO(); _im.save(_b6, 'PNG'); data[_k] = 'data:image/png;base64,' + base64.b64encode(_b6.getvalue()).decode()
import roof_texture as _rft                                           # SF72: terracotta roof tiles (same painting as the game)
_b11 = _io.BytesIO(); _rft.paint().convert('RGB').save(_b11, 'JPEG', quality=88); data['rooftex'] = 'data:image/jpeg;base64,' + base64.b64encode(_b11.getvalue()).decode()
import ad_texture as _adt                                             # SF71: our 1990s ad panels (same atlas as the game)
_b10 = _io.BytesIO(); _adt.paint().convert('RGB').save(_b10, 'JPEG', quality=88); data['adtex'] = 'data:image/jpeg;base64,' + base64.b64encode(_b10.getvalue()).decode()
data['cxbuildings'] = _cxmeta['buildings']
import step_texture as _st
import tower_lamp_texture as _lt
_b3 = _io.BytesIO(); _lt.paint(sm.COLORS['tower_lamps']).save(_b3, 'PNG')
data['lamptex'] = 'data:image/png;base64,' + base64.b64encode(_b3.getvalue()).decode()     # SF48
_b2 = _io.BytesIO(); _st.paint(colour=sm.COLORS.get('slope', '#c9c3b5')).convert('RGB').save(_b2, 'JPEG', quality=85)
data['steptex'] = 'data:image/jpeg;base64,' + base64.b64encode(_b2.getvalue()).decode()     # SF47
import sys as _sys2
_sys2.path[:0] = ['/home/claude/sfgame', '/home/claude/tc/apf_stadium_toolchain', '/home/claude/tc/apf_stadium_toolchain/tools']
import soldier_shade as _SS                   # SF91 (rule 6): the viewer's light comes from the one SUN dict
_sun = ', '.join(f'{400 * v:.1f}' for v in _SS.SUN['afternoon'])
html = html.replace('__DATA__', json.dumps(data, separators=(',', ':'))).replace('__TAG__', TAG).replace('__SUNPOS__', _sun)
open(OUT, 'w').write(html)
print(OUT, len(html))
