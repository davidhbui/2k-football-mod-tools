"""In-place stadium replacement: keep every Firebird structure byte, rewrite only data inside existing buffers.

The community APF 2K8 tools only ever change model data "same topology, POSITION only": node
records, draw records, index/vertex buffer sizes and offsets are never touched.  This writer
follows the same boundary but uses it to place a whole new model:

  * every draw record keeps its first/count/minv/range/material exactly;
  * a draw's index slice is rewritten in place (same length; the unused tail repeats the last
    index = degenerate triangles), its vertex window [minv, minv+range) is rewritten in place
    in the node's own vertex layout, unused window vertices collapse to one point below the field;
  * seats go only into draws that already use the seat material (37), the light panels /
    scoreboard / ad panels only into the draws that already use 62 / 77 / 61, everything else into
    draws that use Firebird's generic material 9;
  * nodes/draws that receive nothing are collapsed (POSITION only), the kept nodes (warning track,
    play clocks, flags, emitters, flame bursts) are untouched;
  * only the bounding sphere of each node is refreshed.
The SCNE part keeps its exact length, so the package layout does not move either.
"""
import sys, json, hashlib, struct, argparse
import numpy as np
sys.path.insert(0, 'tools'); sys.path.insert(0, '.')
from apf_scne_mesh_writer import NewMesh, encode_vertices, triangles_to_strip, bounding_sphere, RESTART
import apf_scene
import cleveland_model as cm
from render_cle import build
from cle_common import tangents, KEEP, ANIMATED

LIT_UV = np.array([0.06, 0.10])
SCENES = {'day': '0x02bae370', 'afternoon': '0x58e43dde', 'night': '0xac40874a'}
HIDE = struct.pack('>3f', cm.FIELD_X, -5000.0, 0.0)
WM_STRUCT = ['group76', 'level1stands', 'level2stands', 'level3stands', '|luxbox_facade']
WM_SEATS = ['level0seats_group', 'level1seats_group', 'level2seats_group', 'level3seats_group']
DONORS = {
    # War Memorial Stadium (Top Guns): day 472, afternoon 258, night 800; one shared SCNE
    'wm': dict(source='v258/part-00.bin', keep={'emitter_steamA01', 'emitter_steamA02', 'emitter_steamA03'},
               scenes={'day': '0x4c6cc084', 'afternoon': '0x29bd758a', 'night': '0x7ef79c57'},
               crowd_src_sha='4e767ba717118eba', crowd_src='/mnt/user-data/uploads/APF Stadiums/Stadium Kit/scan/outer_0258/crowdanchor.CDAN.part0.bin',
               tints={14: (0.08, 0.13, 0.05, 1.0),     # grass (concrete tex 9 tinted; in-game light ~4x on flat ground)
                      27: (0.19, 0.12, 0.075, 1.0),   # dirt warning track
                      60: (0.03, 0.10, 0.30, 1.0),    # blue seats (seat tex 41, constant cushion texel)
                      61: (0.32, 0.035, 0.03, 1.0),   # red box seats (lower deck, first 10 rows)
                      10: (0.38, 0.37, 0.34, 1.0),    # WM65: lighter, warmer weathered concrete (photo)
                      29: (0.10, 0.115, 0.11, 1.0),   # charcoal roof + dark green-grey steel (tex 3)
                      28: (0.05, 0.09, 0.28, 1.0),    # blue field-wall padding (tex 14)
                      31: (1.2, 1.2, 1.1, 1.0),       # light-bank panels (tex 14)
                      # WM20: more slots -- 5 = flat purple-grey tex 2 tinted to the concrete shade, 37 = third seat
                      # material (red upper deck), 62/63 = dark panel textures as dark steel, 64 = Landmark's padded
                      # field wall (tex 59/60) in Browns blue
                      5: (0.57, 0.75, 0.56, 1.0),
                      37: (0.40, 0.29, 0.05, 1.0),     # WM33: yellow upper-deck seats (seat tex 41)
                      62: (1.97, 2.23, 2.02, 1.0),     # WM71: texel 60 -> the roof-band green (118, 134, 121)
                      63: (1.20, 1.37, 1.23, 1.0),     # WM71: texel 98 -> the same green
                      64: (0.10, 0.18, 0.55, 1.0),
                      16: (0.29, 0.28, 0.26, 1.0),     # WM39: concrete overflow (flat grey tex 21, was tinted red)
                      13: (0.48, 0.47, 0.43, 1.0),     # WM39: concrete overflow (grey tex 17)
                      11: (0.65, 0.63, 0.58, 1.0),     # WM39: concrete overflow (grey tex 11)
                      25: (0.55, 0.58, 0.60, 1.0),    # WM23: end-of-stand steel mesh screen (Landmark mesh tex 32)
                      26: (0.30, 0.29, 0.27, 1.0),    # WM40: sloped step base (Landmark step tex 34 + normal map 35)
                      34: (0.42, 0.36, 0.30, 1.0)},   # WM40: tan masonry end block (tex 38)
               groups=[('lamps', ['lamps'], [75], ['group532']),       # WM12: Cleveland lamp banks in the light ring's lamp slots
                       ('grass', ['grass'], [14], ['warning_track']),
                       ('track', ['track'], [27], ['level3stands']),
                       ('seat_box', ['seat_box'], [61], None),              # red = boxes + upper deck below the cross aisle
                       ('seat_yellow', ['seat_yellow'], [37], None),        # WM33: yellow upper section
                       ('seat_main', ['seat_main'], [60], None),            # blue = lower deck + bleachers
                       ('ads', ['ads'], None, ['signs_group']),
                       ('padwall', ['padwall'], [64, 28], None),            # WM20: Landmark's padded wall first
                       ('lights', ['lights'], [31], None),
                       ('dark', ['roof', 'scoreboard'], [29], None),         # WM68: roof, box windows, board back stay charcoal
                       ('steel', ['metal'], [62, 63, 29], None),              # WM68: steel grey-green (photo); overflow -> 29
                       ('screen', ['screen'], [25], None),
                       ('masonry', ['concrete_light'], [34], None),           # WM40: tan tex 38 (26 now = step base)
                       ('structure', ['concrete', 'column', 'glass'], [10, 16, 13, 11], None),   # WM39: no material 5
                       ('steps', ['steps'], [26, 10, 16, 13, 11], None)]),  # WM40: Landmark-style sloped base (tex 34 steps)
}
GROUPS = [  # (group name, part keys, materials whose draws may hold it)
    ('seats', ['seat_red', 'seat_blue'], [37]),
    ('lights', ['lights'], [62, 9]),
    ('scoreboard', ['scoreboard'], [77]),
    ('ads', ['ads'], [61]),
    ('structure', ['concrete', 'concrete_light', 'roof', 'padwall', 'metal', 'dirt', 'glass'], [9]),
]


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--tag', required=True)
    ap.add_argument('--donor', default='firebird', choices=['firebird', 'wm'])
    ap.add_argument('--crowd', default='cleveland_crowd_v8.cdan.bin')
    ap.add_argument('--desc', default='')
    A = ap.parse_args()
    if A.donor == 'wm':
        D = DONORS['wm']
        lit = json.load(open('lit_uv_wm.json'))
        lit_by = {'day': lit['0472'], 'afternoon': lit['0258'], 'night': lit['0800']}
        keep, groups, scenes = D['keep'], D['groups'], D['scenes']
        src = D['source']; crowd_src_sha = hashlib.sha256(open(D['crowd_src'], 'rb').read()).hexdigest()
    else:
        lit_by = {t: list(LIT_UV) for t in SCENES}
        keep, groups, scenes = KEEP, GROUPS, SCENES
        src = 'o14/part-00.bin'; crowd_src_sha = 'b2ccf93ea775168c3f0e675401bfcf8f39406f1385de146b78c0637ae346a83d'
    orig = open(src, 'rb').read()
    sc = apf_scene.parse_scene_system_part(orig, outer_index=14, inner_index=8)
    parts, extra, field_hull = build()
    global BANKS, SCOREBOARD
    BANKS = extra.get('banks', [])
    SCOREBOARD = extra.get('scoreboard')
    tints = {}
    if A.donor == 'wm':
        import cle_ground
        parts['grass'], parts['track'] = cle_ground.build_ground(field_hull=field_hull)
        tints = D.get('tints', {})
        parts['seat_box'], parts['seat_main'] = split_seats(parts)
        # WM41: the dark group can land in Landmark's stair-rail materials 62/63 (alpha-cut textures 55/57, 65 % holes)
        # -> poles and frames came out dashed.  Pin all dark parts to one opaque texel of those textures.
        for k in ('roof', 'metal', 'scoreboard'):
            if len(parts[k].arrays()[3]):
                parts[k] = Sub([parts[k].arrays()], DARK_UV)
    crowd = open(A.crowd, 'rb').read()
    cache = {}
    import os as _os
    SHADE = {t for t in _os.environ.get('CLE_SHADE', '').split(',') if t}     # WM75: e.g. 'day,afternoon'
    for tod, nid in scenes.items():
        key = ('shade', tod) if tod in SHADE else tuple(lit_by[tod])
        if key not in cache:
            if tod in SHADE:
                import cle_shade
                lit_arg = (lambda tt: (lambda P_, N_: cle_shade.lm_uv(P_ - np.array([cm.FIELD_X, 0, 0]), N_, tt)))(tod)
            else:
                lit_arg = np.array(lit_by[tod])
            cache[key] = fill_scene(orig, sc, parts, keep, groups, lit_arg)
        new, report, touched = cache[key]
        new = set_tints(new, tints)
        new = hide_emitters(new, sc)
        fn = f'cleveland_{A.tag}_{tod}.scne.bin'
        open(fn, 'wb').write(new)
        r = {'schema': 'apf2k8_stadium_scne_replacement/v1', 'outer_name_id': nid, 'inner_name': 'stadium', 'inner_type': 'SCNE',
             'source_part_sha256': hashlib.sha256(orig).hexdigest(), 'source_part_length': len(orig),
             'new_part_file': fn, 'new_part_sha256': hashlib.sha256(new).hexdigest(), 'new_part_length': len(new),
             'description': f'Cleveland {A.tag} ({tod}): {A.desc}', 'time_of_day': tod,
             'look_for': 'Cleveland built inside the host stadium\'s own buffers (no structural change).',
             'extra_parts': [{'inner_name': 'crowdanchor', 'inner_type': 'CDAN', 'source_sha256': crowd_src_sha,
                              'new_file': A.crowd, 'new_sha256': hashlib.sha256(crowd).hexdigest()}],
             'edits': report}
        json.dump(r, open(f'cleveland_{A.tag}_{tod}.json', 'w'), indent=1)
        by = {}
        for e in report:
            by.setdefault(e['group'], [0, 0]); by[e['group']][0] += 1; by[e['group']][1] += e['vertices']
        print(tod, fn, 'filled (draws, vertices):', by, 'nodes touched', len(touched))


class Sub:
    """A triangle subset of model parts, re-indexed; optional constant UV."""
    def __init__(self, pieces, uv=None):
        self.pieces, self.uv = pieces, uv

    def arrays(self, dx=0.0):
        Ps, Ns, UVs, Ts, base = [], [], [], [], 0
        for P, N, UV, T in self.pieces:
            used = np.unique(T); remap = -np.ones(len(P), int); remap[used] = np.arange(len(used))
            Ps.append(P[used]); Ns.append(N[used]); UVs.append(UV[used]); Ts.append(remap[T] + base); base += len(used)
        P, N, UV, T = np.vstack(Ps), np.vstack(Ns), np.vstack(UVs), np.vstack(Ts)
        P = P.copy(); P[:, 0] += dx
        if self.uv is not None:
            UV = np.tile(self.uv, (len(P), 1))
        return P, N, UV, T


BANKS = []
# WM39: Landmark's outer shells -- geometry put here did not draw from inside the bowl (missing bleacher steps)
NO_FILL_NODES = {'group76', 'polySurface22242', 'polySurface22235'}
GLOW_NODE = 'group537'          # Landmark glow sprites: POSITION corner, NORMAL, TEXCOORD0 corner 0/1, TEXCOORD1 centre
GLOW_GRID = (10, 4)             # WM76: back to the WM24 grid (all 230 sprites, 39/39/38/38/38/38), WM74 size kept
GLOW_BEHIND = 170.0             # cm behind the lamp face (back panel is 70 cm behind the glow centre)
GLOW_HALF = 360.0               # WM74: sprite half size (cm); pitch 350 x 450 cm on the 2800 x 900 rack


def snorm1010(v):
    q = [int(round(max(-1.0, min(1.0, c)) * 511)) & 0x3FF for c in v]
    return q[0] | (q[1] << 10) | (q[2] << 20)


def place_glows(buf, node, banks):
    """Write glow sprites onto the lamp banks (centre AND corners), leaving the remaining sprites hidden."""
    st = node['meshes'][0]['streams'][0]
    decl = {d['indexed_semantic']: d['byte_offset'] for d in node['vertex_declarations']}
    nmax = node['meshes'][0]['vertex_count'] // 4
    k = 0
    quota = [nmax // len(banks) + (1 if bi < nmax % len(banks) else 0) for bi in range(len(banks))]
    for bi, b in enumerate(banks):
        c0, R, U, F = (np.array(b[x], float) for x in ('centre', 'right', 'up', 'face'))
        gx, gy = GLOW_GRID
        cells = [(i, j) for j in range(gy) for i in range(gx)]
        if quota[bi] < len(cells):                      # drop cells from the middle of the top row
            drop = len(cells) - quota[bi]
            mid = gx * (gy - 1) + gx // 2
            cells = [c for n_, c in enumerate(cells) if not (mid - drop // 2 <= n_ < mid - drop // 2 + drop)]
        for i, j in cells[:quota[bi]]:
            if True:
                if k >= nmax:
                    return k
                c = c0 + R * (b['w'] * ((i + 0.5) / gx - 0.5)) + U * (b['h'] * ((j + 0.5) / gy - 0.5))
                r, u = R * GLOW_HALF, U * GLOW_HALF
                corners = (c + r - u, c - r - u, c + r + u, c - r + u)      # same order as Landmark: (1,1)(1,0)(0,1)(0,0)
                for q, P in enumerate(corners):
                    o = st['start'] + (4 * k + q) * st['stride']
                    struct.pack_into('>3f', buf, o + decl['POSITION0'], *P)
                    struct.pack_into('>3f', buf, o + decl['TEXCOORD1'], *c)
                    struct.pack_into('>I', buf, o + decl['NORMAL0'], snorm1010(F))
                k += 1
    # WM13: the spare sprites must not sit under the field (from the field, a point below/behind the
    # camera still produced lens flares in the sky).  Park them, zero-sized, just behind each bank's
    # steel back panel so they are hidden and any flare they cause sits on a real tower.
    placed, j = k, 0
    while k < nmax:
        b = banks[j % len(banks)]; j += 1
        c = np.array(b['centre'], float) - np.array(b['face'], float) * GLOW_BEHIND
        for q in range(4):
            o = st['start'] + (4 * k + q) * st['stride']
            struct.pack_into('>3f', buf, o + decl['POSITION0'], *c)
            struct.pack_into('>3f', buf, o + decl['TEXCOORD1'], *c)
            struct.pack_into('>I', buf, o + decl['NORMAL0'], snorm1010(b['face']))
        k += 1
    return placed


FLARE_MARKER = 'FIXUPLIGHTFLARES_MARKER'.encode('utf-16-be')


def flare_table(buf):
    """Landmark's light-flare table (lens flares / player highlights): u32 count, 12 pad, then count x 32-byte
    records (x, y, z, 1.0, u32 2, u32 id, 0, 0).  Returns (records_offset, count) or None."""
    i = bytes(buf).find(FLARE_MARKER)
    if i < 0:
        return None
    o = (i + len(FLARE_MARKER) + 2 + 15) // 16 * 16
    n = struct.unpack_from('>I', buf, o)[0]
    base = o + 16
    for k in range(n):
        assert struct.unpack_from('>fI', buf, base + k * 32 + 12) == (1.0, 2), 'unexpected flare record layout'
    return base, n


def move_flares(buf, node):
    """WM14: every flare record follows its glow sprite's centre (records are in sprite order)."""
    ft = flare_table(buf)
    st = node['meshes'][0]['streams'][0]
    decl = {d['indexed_semantic']: d['byte_offset'] for d in node['vertex_declarations']}
    nspr = node['meshes'][0]['vertex_count'] // 4
    assert ft and ft[1] == nspr, ('flare table does not match glow sprites', ft, nspr)
    base, n = ft
    for k in range(n):
        c = struct.unpack_from('>3f', buf, st['start'] + 4 * k * st['stride'] + decl['TEXCOORD1'])
        struct.pack_into('>3f', buf, base + k * 32, *c)
    return base, n


LIGHTBANK_TOWERS = (0, 1, 3, 4)   # WM16: lightbank0..3 markers -> the four sideline towers (curve towers have none)


def lightbank_markers(buf):
    """Landmark's lens-flare markers 'lightbank<k>markerShape': the shape record holds a self-relative (+1)
    pointer to its UTF-16 name; the transform's translation (x, y, z, 1) sits 16 bytes before it and a copy
    (x, y, z, 0) 32 bytes after.  Returns [(translation_offset, copy_offset)] for k = 0..3 (missing -> None)."""
    raw = bytes(buf)
    a = np.frombuffer(raw[:len(raw) // 4 * 4], '>u4').astype(np.int64)
    pos = np.arange(len(a), dtype=np.int64) * 4
    out = []
    for k in range(8):
        name = f'lightbank{k}markerShape'.encode('utf-16-be') + b'\0\0'
        so = raw.find(name)
        if so < 0:
            break
        hit = np.where(pos + a - 1 == so)[0]
        assert len(hit) == 1, ('lightbank pointer', k, hit)
        p = int(hit[0]) * 4
        t, c = p - 0x10, p + 0x20
        tv, cv = struct.unpack_from('>4f', raw, t), struct.unpack_from('>4f', raw, c)
        assert tv[3] == 1.0 and cv[3] == 0.0 and tv[:3] == cv[:3], ('lightbank layout', k, tv, cv)
        out.append((t, c))
    return out


def move_lightbanks(buf, banks):
    moved = []
    for k, (t, c) in enumerate(lightbank_markers(buf)):
        b = banks[LIGHTBANK_TOWERS[k % len(LIGHTBANK_TOWERS)] % len(banks)]
        x, y, z = b['centre']
        struct.pack_into('>4f', buf, t, x, y, z, 1.0)
        struct.pack_into('>4f', buf, c, x, y, z, 0.0)
        moved.append((k, t, (round(x), round(y), round(z))))
    return moved


SCOREBOARD = None                 # set in main from extra['scoreboard'] (WM18)
SCREEN_FRONT = 40.0               # video screen centre this far in front of the scoreboard face (cm)


def marker_translation(buf, shape_name):
    """(translation_offset, copy_offset) of a marker transform found through its shape name (see lightbank_markers)."""
    raw = bytes(buf)
    name = shape_name.encode('utf-16-be') + b'\0\0'
    so = raw.find(name)
    assert so >= 0, shape_name
    a = np.frombuffer(raw[:len(raw) // 4 * 4], '>u4').astype(np.int64)
    hit = np.where(np.arange(len(a), dtype=np.int64) * 4 + a - 1 == so)[0]
    assert len(hit) == 1, (shape_name, hit)
    p = int(hit[0]) * 4
    t, c = p - 0x10, p + 0x20
    tv, cv = struct.unpack_from('>4f', raw, t), struct.unpack_from('>4f', raw, c)
    assert tv[3] == 1.0 and cv[3] == 0.0 and tv[:3] == cv[:3], (shape_name, tv, cv)
    return t, c


def jumbotron_section(buf, k):
    """Offset of jumbotron_<k>'s position record (x, y, z, 0) after its STADIUMPREPAREJUMBOTRONS marker."""
    raw = bytes(buf)
    tag = ''.join(ch + '_' for ch in f'jumbotron{k}')[:-1]
    i = raw.find(tag.encode('utf-16-be'))
    assert i >= 0, tag
    mk = 'STADIUMPREPAREJUMBOTRONS_MARKER'.encode('utf-16-be')
    j = raw.find(mk, i)
    assert 0 <= j - i < 0x60, 'jumbotron marker'
    o = (j + len(mk) + 2 + 15) // 16 * 16
    assert struct.unpack_from('>I', raw, o)[0] == 5, 'jumbotron record count'
    pos = o + 16
    assert struct.unpack_from('>f', raw, pos + 12)[0] == 0.0 and struct.unpack_from('>I', raw, pos + 16)[0] == 2
    return pos


def move_jumbotrons(buf, sb):
    """WM18: Cleveland has ONE video board.  The +z screen (jumbotron_1 / jumboMarker_01Shape, already facing the
    field from the bleacher end) goes onto the scoreboard's centre board; the other (jumbotron_0 /
    jumboMarker_02Shape) is parked inside the scoreboard box, facing away, so it is never seen."""
    moved = []
    bc = np.array(sb['board_centre'], float); bc[2] -= SCREEN_FRONT
    ins = np.array(sb['inside'], float)
    for sec, shape, target in ((1, 'jumboMarker_01Shape', bc), (0, 'jumboMarker_02Shape', ins)):
        t, c = marker_translation(buf, shape)
        old_m = np.array(struct.unpack_from('>3f', buf, t))
        so = jumbotron_section(buf, sec)
        old_s = np.array(struct.unpack_from('>3f', buf, so))
        struct.pack_into('>4f', buf, t, *target, 1.0)
        struct.pack_into('>4f', buf, c, *target, 0.0)
        # keep the section's sideways/vertical offset from its marker, but not the depth (stay in front of the face)
        off = old_s - old_m; off[2] = 0.0
        off[0] = 0.0          # WM61: no sideways offset -- the screen centres on the board (user screenshot)
        struct.pack_into('>3f', buf, so, *(target + off))
        moved.append((shape, [round(v) for v in target], f'jumbotron_{sec}', [round(v) for v in target + off]))
    return moved


DIGIT_NODE = 'jumbowall_north'     # WM60: Landmark's live scoreboard digits (one material per digit)
DIGIT_MATS = {41, 45, 46, 47, 48, 49, 50, 51, 52, 53, 54, 55, 56, 57}


def place_digits(buf, orig, node, draws, digits):
    """Move each live-digit draw's field-facing (+z wall) quad onto its scoreboard cell (same corner order and uv),
    hide the copy on the other end wall.  Returns the number of digits placed."""
    st = node['meshes'][0]['streams'][0]
    po = [d['byte_offset'] for d in node['vertex_declarations'] if d['indexed_semantic'] == 'POSITION0'][0]
    placed = 0
    for w in draws:
        minv, rng, mat = w[5], w[6], w[8]
        offs = [st['start'] + v * st['stride'] + po for v in range(minv, minv + rng)]
        P = np.array([struct.unpack_from('>3f', orig, o) for o in offs])
        front = P[:, 2] > 0
        q = P[front]
        x0, x1, y0, y1 = q[:, 0].min(), q[:, 0].max(), q[:, 1].min(), q[:, 1].max()
        xl, xr, yb, yt, z = digits[mat]                      # xl = left as seen from the field = larger x
        for o, p_, f in zip(offs, P, front):
            if f:
                tx = xr + (p_[0] - x0) / (x1 - x0) * (xl - xr)
                ty = yb + (p_[1] - y0) / (y1 - y0) * (yt - yb)
                struct.pack_into('>3f', buf, o, tx + cm.FIELD_X, ty, z)
            else:
                buf[o:o + 12] = HIDE
        placed += 1
    return placed


DARK_UV = (0.127, 0.018)   # WM41: opaque in tex 55 and 57 (and tex 3)
SEAT_UV = (0.3, 0.2)   # a cushion texel of seat texture 41 (flat colour: no moire)
BOX_ROWS = 10


def split_seats(parts, p=cm.PARAMS):
    """Red box seats = the lower deck's first BOX_ROWS rows; every other seat blue."""
    P, N, UV, T = parts['seat_red'].arrays()
    cy = P[T][:, :, 1].mean(1)
    box = cy < p['L_FRONT'] + BOX_ROWS * p['L_RISE'] + 0.5 * p['L_RISE']
    Pb, Nb, UVb, Tb = parts['seat_blue'].arrays()
    # WM19: real per-seat UVs (Landmark layout) instead of one flat texel
    # WM20: the model already splits red (boxes + upper deck) from blue (lower deck + bleachers)
    return (Sub([(P, N, UV, T)], None), Sub([(Pb, Nb, UVb, Tb)], None))


def material_tint_offset(d, mat):
    """Offset of the 4 tint floats (after the 0x00011d02 tag) inside material `mat`'s payload."""
    u32 = lambda o: struct.unpack_from('>I', d, o)[0]
    mc = u32(0x30); mp = 0x38 + u32(0x38) - 1
    s = mp + mat * 0x28 + 0x20 + u32(mp + mat * 0x28 + 0x20) - 1
    e = mp + (mat + 1) * 0x28 + 0x20 + u32(mp + (mat + 1) * 0x28 + 0x20) - 1 if mat + 1 < mc else s + 0x300
    hits = [o + 4 for o in range(s, e - 19, 4) if u32(o) == 0x00011d02]
    assert len(hits) == 1, (mat, hits)
    return hits[0]


def hide_emitters(data, sc, names=('emitter_steamA01', 'emitter_steamA02', 'emitter_steamA03'), y=-100000.0):
    """WM79: Landmark's steam puffs -- move the emitter nodes (hierarchy vector_a / vector_b = world position)
    1 km under the ground so their particles never show."""
    buf = bytearray(data)
    for n in sc['nodes']:
        if n['name'] in names:
            o = n['hierarchy']['records'][0]['offset']
            for k in (0, 16):
                struct.pack_into('>f', buf, o + k + 4, y)
    return bytes(buf)


def set_tints(data, tints):
    buf = bytearray(data)
    for mat, rgba in tints.items():
        struct.pack_into('>4f', buf, material_tint_offset(data, mat), *rgba)
    assert len(buf) == len(data)
    return bytes(buf)


def fill_scene(orig, sc, parts, KEEP, groups, LIT_UV):
    buf = bytearray(orig)

    slots, node_by = [], {}
    digit_draws, digit_node = [], None
    for n in sc['nodes']:
        node_by[n['index']] = n
        if n['name'] in KEEP or (n['hierarchy'] or {}).get('count', 1) != 1 or not n['meshes']:
            continue
        for k in range(n['draw_record_count']):
            w = struct.unpack_from('>12I', orig, n['draw_record_offset'] + k * 0x30)
            if n['name'] == DIGIT_NODE and w[8] in DIGIT_MATS and SCOREBOARD and SCOREBOARD.get('digits'):
                digit_draws.append(w); digit_node = n
                continue
            slots.append({'node': n['index'], 'name': n['name'], 'k': k, 'first': w[1], 'count': w[2],
                          'minv': w[5], 'range': w[6], 'mat': w[8], 'used': 0, 'anim': n['name'] in ANIMATED})
    report, touched = [], set()

    def pos_off(n):
        return [d for d in n['vertex_declarations'] if d['indexed_semantic'] == 'POSITION0'][0]['byte_offset']

    def hide_window(s, start):
        n = node_by[s['node']]; st = n['meshes'][0]['streams'][0]
        po = pos_off(n)
        # glow-sprite nodes (Landmark group537, Firebird group476-489) keep the sprite CENTRE in a float32x3
        # TEXCOORD1 and draw each sprite from its corners relative to it; hiding only POSITION blows every
        # sprite up to ~100 m (the giant glare).  Move the centre too, so the sprites collapse to nothing.
        extra = [d['byte_offset'] for d in n['vertex_declarations']
                 if d['indexed_semantic'] != 'POSITION0' and d['format_name'] == 'float32x3']
        for v in range(s['minv'] + start, s['minv'] + s['range']):
            o = st['start'] + v * st['stride']
            buf[o + po:o + po + 12] = HIDE
            for eo in extra:
                buf[o + eo:o + eo + 12] = HIDE

    for g in groups:
        gname, keys, mats = g[0], g[1], g[2]
        nodes_ok = g[3] if len(g) > 3 else None
        Ps, Ns, UVs, tl, base = [], [], [], [], 0
        for k in keys:
            P, N, UV, T = parts[k].arrays(dx=cm.FIELD_X)
            if not len(T):
                continue
            Ps.append(P); Ns.append(N); UVs.append(UV)
            tl += [tuple(t + base) for t in T]
            base += len(P)
        if not tl:
            continue
        P = np.vstack(Ps); N = np.vstack(Ns); UV = np.vstack(UVs)
        TAN = tangents(P, UV, np.array(tl))
        cand = sorted([s for s in slots if (mats is None or s['mat'] in mats) and (nodes_ok is None or s['name'] in nodes_ok)
                       and not s['anim'] and not s['used'] and s['name'] not in NO_FILL_NODES],
                      key=lambda s: ((mats.index(s['mat']) if mats else 0), -s['range']))
        cur = 0
        for s in cand:
            if cur >= len(tl):
                break
            # largest run of triangles that fits this draw's vertex window and index slice
            verts, j = set(), cur
            while j < len(tl):
                new = set(tl[j]) - verts
                if len(verts) + len(new) > s['range']:
                    break
                verts |= new; j += 1
            while j > cur:
                vid = sorted({v for t in tl[cur:j] for v in t})
                remap = {v: i for i, v in enumerate(vid)}
                custom = getattr(parts[keys[0]], 'strip', None) if len(keys) == 1 else None
                if custom is not None and cur == 0 and j == len(tl):
                    strip = [remap[v] for v in custom]
                else:
                    strip = triangles_to_strip(np.array([[remap[v] for v in t] for t in tl[cur:j]]))
                if len(strip) <= s['count']:
                    break
                j = cur + max(1, int((j - cur) * 0.93)) if j - cur > 1 else cur
            if j == cur:
                continue
            n = node_by[s['node']]; st = n['meshes'][0]['streams'][0]
            vid = np.array(vid)
            uv1 = LIT_UV(P[vid], N[vid]) if callable(LIT_UV) else np.tile(LIT_UV, (len(vid), 1))   # WM75: baked shadows per vertex
            mesh = NewMesh(positions=P[vid], normals=N[vid], uv0=UV[vid], uv1=uv1, tangents=TAN[vid], groups=[])
            raw = encode_vertices(n['vertex_declarations'], st['stride'], mesh)
            o = st['start'] + s['minv'] * st['stride']
            buf[o:o + len(raw)] = raw
            hide_window(s, len(vid))
            idx = [RESTART if i == RESTART else i + s['minv'] for i in strip]
            idx += [idx[-1]] * (s['count'] - len(idx))
            struct.pack_into(f'>{len(idx)}H', buf, n['index_offset'] + s['first'] * 2, *idx)
            s['used'] = len(vid); touched.add(s['node'])
            report.append({'group': gname, 'node': s['name'], 'draw': s['k'], 'material': s['mat'],
                           'vertices': int(len(vid)), 'window': s['range'], 'indices': len(strip), 'slice': s['count']})
            cur = j
        left = len({v for t in tl[cur:] for v in t}) if cur < len(tl) else 0
        if cur < len(tl):
            raise SystemExit(f'{gname}: {len(tl) - cur} triangles ({left} vertices) did not fit the available draws')

    # everything that received nothing: hide
    for s in slots:
        if not s['used']:
            hide_window(s, 0)
    # WM12: glow sprites on the Cleveland lamp banks
    gl = [n for n in sc['nodes'] if n['name'] == GLOW_NODE]
    if BANKS and gl:
        # check the flare table still mirrors the ORIGINAL sprite centres before anything moves
        ft = flare_table(buf)
        if ft:
            st0 = gl[0]['meshes'][0]['streams'][0]
            t1 = {d['indexed_semantic']: d['byte_offset'] for d in gl[0]['vertex_declarations']}['TEXCOORD1']
            for k in range(ft[1]):
                a = struct.unpack_from('>3f', orig, st0['start'] + 4 * k * st0['stride'] + t1)
                b = struct.unpack_from('>3f', orig, ft[0] + k * 32)
                assert a == b, ('flare record', k, a, b)
        placed = place_glows(buf, gl[0], BANKS)
        if SCOREBOARD:
            jm = move_jumbotrons(buf, SCOREBOARD)
            report.append({'group': 'jumbotrons', 'node': 'markers', 'draw': 0, 'material': 0, 'vertices': len(jm),
                           'window': len(jm), 'indices': 0, 'slice': 0, 'moved': jm})
        lb = move_lightbanks(buf, BANKS)
        report.append({'group': 'lightbanks', 'node': 'markers', 'draw': 0, 'material': 0, 'vertices': len(lb),
                       'window': len(lb), 'indices': 0, 'slice': 0, 'moved': lb})
        if ft:
            fb, fn = move_flares(buf, gl[0])
            report.append({'group': 'flares', 'node': GLOW_NODE, 'draw': 0, 'material': 1, 'vertices': fn,
                           'window': fn, 'indices': 0, 'slice': 0, 'table_offset': fb})
        report.append({'group': 'glow', 'node': GLOW_NODE, 'draw': 0, 'material': 1, 'vertices': placed * 4,
                       'window': gl[0]['meshes'][0]['vertex_count'], 'indices': 0, 'slice': 0})
        touched.add(gl[0]['index'])
    if digit_draws:
        nd = place_digits(buf, orig, digit_node, digit_draws, SCOREBOARD['digits'])
        report.append({'group': 'digits', 'node': DIGIT_NODE, 'draw': 0, 'material': 0, 'vertices': nd * 4,
                       'window': nd, 'indices': 0, 'slice': 0})
        touched.add(digit_node['index'])
    # refresh bounding spheres of nodes we filled
    for i in touched:
        n = node_by[i]; st = n['meshes'][0]['streams'][0]; po = pos_off(n)
        V = n['meshes'][0]['vertex_count']
        pts = np.array([struct.unpack_from('>3f', buf, st['start'] + v * st['stride'] + po) for v in range(V)])
        pts = pts[pts[:, 1] > -4000] if (pts[:, 1] > -4000).any() else pts
        c, r = bounding_sphere(pts)
        f = n['offset']
        struct.pack_into('>f', buf, f + 0x10, float(r))
        for k in range(3):
            struct.pack_into('>f', buf, f + 0x30 + 4 * k, float(c[k]))

    new = bytes(buf)
    assert len(new) == len(orig)
    assert not apf_scene.parse_scene_system_part(new, outer_index=14, inner_index=8)['portme']
    return new, report, touched


if __name__ == '__main__':
    main()
