"""SF39: Soldier Field written into Metro Stadium's own buffers (same-topology writer, as Cleveland WM88).

Usage:  python3 soldier_inplace.py --tag sf39 [--crowd-empty]
Output: soldier_TAG_{day,afternoon,night}.scne.bin + recipe json each, aovis patches, night radiance, crowd.

Changes to Metro's stadium SCNE (all inside existing buffers, part length unchanged):
  * vertex bytes inside each draw's vertex window, index values inside each draw's index slice;
  * bounding spheres of the nodes we fill;
  * material tints (0x00011d02 floats);
  * the 196 glow sprites + light-flare table + 4 lightbank markers follow Soldier's lamps;
  * the two jumbotron markers / screen records: one screen on the north scoreboard, one parked inside it;
  * EXPERIMENT: draw record of level2seats_group -> material 75 (third seat colour).
"""
import os, sys, json, hashlib, struct, argparse
os.environ.setdefault('CLE_FIELD_X', '0')
HERE = os.path.dirname(os.path.abspath(__file__))
TC = '/home/claude/tc/apf_stadium_toolchain'
sys.path.insert(0, HERE); sys.path.insert(0, TC); sys.path.insert(0, TC + '/tools')
os.chdir(TC)                     # cle_common / inplace load their data relative to the toolchain folder
import numpy as np
import apf_scene
from apf_scne_mesh_writer import NewMesh, encode_vertices, bounding_sphere, RESTART
import inplace as IP
from cle_common import tangents
from strip2 import triangles_to_strip_ends as to_strip
sys.path.insert(0, '/home/claude/sf')
import metro_donor as MD
import soldier_game as SG
import soldier_shade as SS

HIDE = struct.pack('>3f', 0.0, -5000.0, 0.0)
GLOW_HALF_K = 0.75        # sprite half size as a fraction of the cell (Landmark 360 cm on 350 x 450 cm cells)
# SF58: light-tower heads get Cleveland-size glows: 3 sprites in a row, 360 cm half size (Landmark WM74), so any
# point of the head is under ~3 sprites like on Landmark's racks; the colonnade attic lamps keep 2 small ones each;
# the spare sprites are parked zero-sized behind the tower heads (Cleveland WM13).
TOWER_BANK_MIN_H = 100.0  # cm: banks this tall are tower heads (colonnade lamps are ~51 cm)
TOWER_SPRITES = 8          # SF68 (user): 8 per tower head, 2 rows of 4
TOWER_GLOW_HALF = 220.0    # SF68 (user): smaller (was 360); at 290 the 8 merged into one slab, 220 keeps 8 distinct spots
COLONNADE_SPRITES = 2
GLOW_PARK = 100.0         # cm behind a tower head's lamp face


def retarget(buf, sc):
    done = []
    for node, k, old, new in MD.RETARGET:
        n = [x for x in sc['nodes'] if x['name'] == node][0]
        o = n['draw_record_offset'] + k * 0x30 + 0x20
        assert struct.unpack_from('>I', buf, o)[0] == old, (node, k)
        struct.pack_into('>I', buf, o, new)
        done.append((node, k, old, new, o))
    return done


def material_range(d, mat):
    u32 = lambda o: struct.unpack_from('>I', d, o)[0]
    mc = u32(0x30); mp = 0x38 + u32(0x38) - 1
    s = mp + mat * 0x28 + 0x20 + u32(mp + mat * 0x28 + 0x20) - 1
    e = mp + (mat + 1) * 0x28 + 0x20 + u32(mp + (mat + 1) * 0x28 + 0x20) - 1
    assert mat + 1 < mc
    return s, e


def copy_materials(buf):
    """SF44: copy a material's whole payload onto another (same size, no self-relative pointers: 59 and 62
    differ only in their tint), e.g. 59 -> 75 so the gold seat draw uses the seat texture."""
    done = []
    shader = lambda m: bytes(buf[0x38 + struct.unpack_from('>I', buf, 0x38)[0] - 1 + m * 0x28 + 8:][:4])
    for a, b in MD.MAT_COPY:
        sa, ea = material_range(bytes(buf), a); sb, eb = material_range(bytes(buf), b)
        assert ea - sa == eb - sb and shader(a) == shader(b), (a, b, ea - sa, eb - sb)
        buf[sb:eb] = bytes(buf[sa:ea])
        done.append((a, b, sb))
    for a, b, keep in getattr(MD, 'STATE_COPY', []):
        sa, ea = material_range(bytes(buf), a); sb, eb = material_range(bytes(buf), b)
        assert ea - sa == eb - sb and shader(a) == shader(b), (a, b)
        kept = {o: bytes(buf[sb + o:sb + o + 4]) for o in keep}
        buf[sb:eb] = bytes(buf[sa:ea])
        for o, w in kept.items():
            buf[sb + o:sb + o + 4] = w
        done.append((a, b, sb, 'state'))
    import tex_patch as _tp
    for m, off, t in getattr(MD, 'NORMAL_SET', []):           # SF64: neutral (concrete) normal maps
        sb, eb = material_range(bytes(buf), m)
        old_ref = struct.unpack_from('>I', buf, sb + off)[0]
        fid = int(_tp.texture_slot(MD.d0, t)[0]['vc_file_id'], 16)
        buf[sb + off:sb + off + 4] = struct.pack('>I', fid)
        done.append((m, off, hex(old_ref), hex(fid), 'normal'))
    return done


def fill_scene(orig, sc, parts, groups, mats, lit):
    buf = bytearray(orig)
    slots, node_by = [], {}
    global LAST_SEAT_NODE
    LAST_SEAT_NODE = max(n['index'] for n in sc['nodes'] if n['name'] in getattr(MD, 'SEAT_NODES', [])) if getattr(MD, 'SEAT_NODES', None) else 10 ** 6
    for n in sc['nodes']:
        node_by[n['index']] = n
        if n['name'] in MD.KEEP or not n['meshes']:
            continue
        h = (n['hierarchy'] or {}).get('count', 1)
        if h != 1 and not (MD.FOODCOURT and n['name'] == 'foodcourt001'):
            continue
        for k in range(n['draw_record_count']):
            w = struct.unpack_from('>12I', orig, n['draw_record_offset'] + k * 0x30)
            slots.append({'node': n['index'], 'name': n['name'], 'k': k, 'first': w[1], 'count': w[2],
                          'minv': w[5], 'range': w[6], 'mat': w[8], 'used': 0})
    report, touched = [], set()

    def pos_off(n):
        return [d for d in n['vertex_declarations'] if d['indexed_semantic'] == 'POSITION0'][0]['byte_offset']

    def hide_window(s, start):
        n = node_by[s['node']]; st = n['meshes'][0]['streams'][0]
        po = pos_off(n)
        extra = [d['byte_offset'] for d in n['vertex_declarations']
                 if d['indexed_semantic'] != 'POSITION0' and d['format_name'] == 'float32x3']
        for v in range(s['minv'] + start, s['minv'] + s['range']):
            o = st['start'] + v * st['stride']
            buf[o + po:o + po + 12] = HIDE
            for eo in extra:
                buf[o + eo:o + eo + 12] = HIDE

    for gname, keys, gmats, nodes_ok in groups:
        Ps, Ns, UVs, tl, base, const = [], [], [], [], 0, False
        for k in keys:
            if k not in parts:          # SF43: e.g. no stadium field inside the wall
                continue
            g = parts[k]
            P, N, UV, T = g.arrays()
            if not len(T):
                continue
            const = const or g.const
            Ps.append(P); Ns.append(N); UVs.append(UV)
            tl += [tuple(t + base) for t in T]
            base += len(P)
        if not tl:
            continue
        P = np.vstack(Ps); N = np.vstack(Ns); UV = np.vstack(UVs)
        TAN = tangents(P, UV, np.array(tl))
        LM = lit(P, N, gname)
        cand = sorted([s for s in slots if s['mat'] in gmats and (nodes_ok is None or s['name'] in nodes_ok) and not s['used']],
                      key=lambda s: (s['node'] > LAST_SEAT_NODE, gmats.index(s['mat']), -s['range']))   # SF70: before the seats first
        cur = 0
        for s in cand:
            if cur >= len(tl):
                break
            verts, j = set(), cur
            while j < len(tl):
                new = set(tl[j]) - verts
                if len(verts) + len(new) > s['range']:
                    break
                verts |= new; j += 1
            def fit(jj):
                vid_ = sorted({v for t in tl[cur:jj] for v in t})
                remap = {v: i for i, v in enumerate(vid_)}
                st_ = to_strip(np.array([[remap[v] for v in t] for t in tl[cur:jj]]))
                return vid_, st_
            vid, strip = fit(j)
            if len(strip) > s['count']:          # SF70: largest chunk whose strip fits the slice (binary search)
                lo, hi = cur, j                  # lo fits (empty), hi does not
                best = None
                while hi - lo > 1:
                    mid = (lo + hi) // 2
                    v_, s_ = fit(mid)
                    if len(s_) <= s['count']:
                        lo, best = mid, (v_, s_)
                    else:
                        hi = mid
                j = lo
                if best is not None:
                    vid, strip = best
            if j == cur:
                continue
            n = node_by[s['node']]; st = n['meshes'][0]['streams'][0]
            vid = np.array(vid)
            uv0 = UV[vid].copy()
            keep_uv = gname in MD.SEAT_UV_GROUPS or gname in MD.PAD_UV_GROUPS or ((gname in MD.WORLD_UV_GROUPS or gname in MD.ADS_UV) and MD.world_uv_ok(s['mat']))
            if not keep_uv:
                uv0[:] = mats[s['mat']][0]           # one flat texel of this draw's own texture
            mesh = NewMesh(positions=P[vid], normals=N[vid], uv0=uv0, uv1=LM[vid], tangents=TAN[vid], groups=[])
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
        if cur < len(tl):
            left = len({v for t in tl[cur:] for v in t})
            raise SystemExit(f'{gname}: {len(tl) - cur} triangles ({left} vertices) did not fit the available draws')
    for s in slots:
        if not s['used']:
            hide_window(s, 0)
    return buf, report, touched, node_by


def place_glows(buf, node, banks):
    """4 sprites per lamp (2 x 2 over its face); POSITION = corners, TEXCOORD1 = centre, NORMAL = facing."""
    st = node['meshes'][0]['streams'][0]
    decl = {d['indexed_semantic']: d['byte_offset'] for d in node['vertex_declarations']}
    nmax = node['meshes'][0]['vertex_count'] // 4
    k = 0
    tower = np.array([b['h'] >= TOWER_BANK_MIN_H for b in banks])
    cnts = np.where(tower, TOWER_SPRITES, COLONNADE_SPRITES).astype(int)
    assert cnts.sum() <= nmax, (cnts.sum(), nmax)
    for bi, b in enumerate(banks):
        c0, R, U, F = (np.array(b[x], float) for x in ('centre', 'right', 'up', 'face'))
        cnt = int(cnts[bi])
        gy = 2 if (cnt >= 4 and (not tower[bi] or cnt >= 8)) else 1; gx = -(-cnt // gy)
        cells = [(i, j) for j in range(gy) for i in range(gx)][:cnt]
        half = TOWER_GLOW_HALF if tower[bi] else GLOW_HALF_K * max(b['w'] / gx, b['h'] / gy)
        for i, j in cells:
            c = c0 + F * 15.0 + R * (b['w'] * ((i + 0.5) / gx - 0.5)) + U * (b['h'] * ((j + 0.5) / gy - 0.5))
            r, u = R * half, U * half
            for q, P in enumerate((c + r - u, c - r - u, c + r + u, c - r + u)):
                o = st['start'] + (4 * k + q) * st['stride']
                struct.pack_into('>3f', buf, o + decl['POSITION0'], *P)
                struct.pack_into('>3f', buf, o + decl['TEXCOORD1'], *c)
                struct.pack_into('>I', buf, o + decl['NORMAL0'], IP.snorm1010(F))
            k += 1
    placed = k
    place_glows.last = {'towers': int(tower.sum()), 'colonnade': int((~tower).sum()), 'placed': k, 'of': nmax,
                        'tower_w_h_cm': [[round(b['w']), round(b['h'])] for b, t in zip(banks, tower) if t]}
    towers = [b for b, t in zip(banks, tower) if t] or banks
    j = 0
    while k < nmax:                              # spare sprites: zero-sized, just behind a tower head
        b = towers[j % len(towers)]; j += 1
        c = np.array(b['centre'], float) - np.array(b['face'], float) * GLOW_PARK
        for q in range(4):
            o = st['start'] + (4 * k + q) * st['stride']
            struct.pack_into('>3f', buf, o + decl['POSITION0'], *c)
            struct.pack_into('>3f', buf, o + decl['TEXCOORD1'], *c)
            struct.pack_into('>I', buf, o + decl['NORMAL0'], IP.snorm1010(b['face']))
        k += 1
    assert k == nmax, (k, nmax)
    return placed


def move_lightbanks(buf, banks):
    """Metro's 4 lightbank markers -> the middle lamp of each colonnade, the south apex mast, the north poles."""
    picks = pick_marker_banks(banks)
    moved = []
    for k, (t, c) in enumerate(IP.lightbank_markers(buf)):
        x, y, z = banks[picks[k % len(picks)]]['centre']
        struct.pack_into('>4f', buf, t, x, y, z, 1.0)
        struct.pack_into('>4f', buf, c, x, y, z, 0.0)
        moved.append((k, t, (round(x), round(y), round(z))))
    return moved


def pick_marker_banks(banks):
    C = np.array([b['centre'] for b in banks])
    want = [(9000, 3400, 0), (-9000, 3400, 0), (0, 3500, -12000), (0, 4600, 15000)]
    return [int(np.argmin(np.linalg.norm(C - np.array(w), axis=1))) for w in want]


def move_jumbotrons(buf, sb):
    """Metro has a screen at each end (jumboMarker_01 / jumbotron_1 = north).  SF61 (user): no video screen --
    both are parked inside Soldier's scoreboard box (the board face now carries the live scoreboard)."""
    moved = []
    ins = np.array(sb['inside'], float)
    for sec, shape, target in ((1, 'jumboMarker_01Shape', ins), (0, 'jumboMarker_02Shape', ins)):
        t, c = IP.marker_translation(buf, shape)
        so = IP.jumbotron_section(buf, sec)
        struct.pack_into('>4f', buf, t, *target, 1.0)
        struct.pack_into('>4f', buf, c, *target, 0.0)
        struct.pack_into('>3f', buf, so, *target)
        moved.append((shape, [round(v) for v in target]))
    return moved


def place_digits(buf, sc, sbd):
    """SF61: the 14 live digit draws (8 vertices = Metro's north-board quad + south-board quad).  The north quad
    goes onto its cell on Soldier's panels (Metro's shape scaled by sbd['k'], centred on the cell, at sbd['z']);
    the south quad collapses onto the north quad's centre (nothing drawn).  UVs / normals stay Metro's."""
    n = [n for n in sc['nodes'] if n['name'] == MD.DIGIT_NODE][0]
    st = n['meshes'][0]['streams'][0]
    po = [d for d in n['vertex_declarations'] if d['indexed_semantic'] == 'POSITION0'][0]['byte_offset']
    done = []
    for k in range(n['draw_record_count']):
        w = struct.unpack_from('>12I', buf, n['draw_record_offset'] + k * 0x30)
        mat = w[8]
        if mat not in sbd['cells']:
            continue
        vs = list(range(w[5], w[5] + w[6]))
        P = np.array([struct.unpack_from('>3f', MD.d0, st['start'] + v * st['stride'] + po) for v in vs])
        north = [i for i, q in enumerate(P) if q[2] > 0]
        assert len(north) == 4, (mat, len(north))
        c0 = P[north].mean(0)
        cell = sbd['cells'][mat]
        cx, cy = cell[:2]
        kk = cell[2] if len(cell) > 2 else sbd['k']          # SF67: per-digit scale
        cn = np.array([cx * 100.0, cy * 100.0, sbd['z'] * 100.0])
        for i, v in enumerate(vs):
            q = cn + (P[i] - c0) * kk if i in north else cn
            q = np.array([q[0], q[1], cn[2]])
            struct.pack_into('>3f', buf, st['start'] + v * st['stride'] + po, *q)
        done.append((mat, k, [round(float(x)) for x in cn]))
    assert len(done) == len(MD.DIGIT_MATS), done
    return n['index'], done


def hide_by_indices(buf, sc):
    """SF53: every index of the named nodes' draws -> the draw's first vertex (degenerate, nothing drawn)."""
    done = []
    for n in sc['nodes']:
        if n['name'] not in getattr(MD, 'HIDE_INDEX_NODES', ()):
            continue
        for k in range(n['draw_record_count']):
            w = struct.unpack_from('>12I', buf, n['draw_record_offset'] + k * 0x30)
            first, count, minv = w[1], w[2], w[5]
            o = n['index_offset'] + 2 * first
            for j in range(count):
                if struct.unpack_from('>H', buf, o + 2 * j)[0] != RESTART:
                    struct.pack_into('>H', buf, o + 2 * j, minv)
        done.append(n['name'])
    return done


def finish(buf, orig, sc, node_by, touched, banks, sb, report, sbd=None):
    gl = [n for n in sc['nodes'] if n['name'] == MD.GLOW_NODE][0]
    ft = IP.flare_table(buf)
    st0 = gl['meshes'][0]['streams'][0]
    t1 = {d['indexed_semantic']: d['byte_offset'] for d in gl['vertex_declarations']}['TEXCOORD1']
    for k in range(ft[1]):
        a = struct.unpack_from('>3f', orig, st0['start'] + 4 * k * st0['stride'] + t1)
        b = struct.unpack_from('>3f', orig, ft[0] + k * 32)
        assert np.allclose(a, b, atol=0.01), ('flare record', k, a, b)
    hidden = hide_by_indices(buf, sc)
    report.append({'group': 'hidden_by_indices', 'nodes': hidden})
    placed = place_glows(buf, gl, banks)
    if sbd:
        di, dg = place_digits(buf, sc, sbd)
        touched.add(di)
        report.append({'group': 'digits', 'node': MD.DIGIT_NODE, 'placed': dg})
    fb, fn = IP.move_flares(buf, gl)
    lb = move_lightbanks(buf, banks)
    jm = move_jumbotrons(buf, sb)
    report += [{'group': 'glow', 'node': MD.GLOW_NODE, 'vertices': placed * 4},
               {'group': 'flares', 'table_offset': fb, 'count': fn},
               {'group': 'lightbanks', 'moved': lb}, {'group': 'jumbotrons', 'moved': jm}]
    touched.add(gl['index'])
    for i in touched:
        n = node_by[i]; st = n['meshes'][0]['streams'][0]
        po = [d for d in n['vertex_declarations'] if d['indexed_semantic'] == 'POSITION0'][0]['byte_offset']
        V = n['meshes'][0]['vertex_count']
        pts = np.array([struct.unpack_from('>3f', buf, st['start'] + v * st['stride'] + po) for v in range(V)])
        pts = pts[pts[:, 1] > -4000] if (pts[:, 1] > -4000).any() else pts
        c, r = bounding_sphere(pts)
        f = n['offset']
        struct.pack_into('>f', buf, f + 0x10, float(r))
        for k in range(3):
            struct.pack_into('>f', buf, f + 0x30 + 4 * k, float(c[k]))


def set_tints(buf, mats):
    for m, (uv, tint, g, t) in mats.items():
        struct.pack_into('>4f', buf, IP.material_tint_offset(bytes(buf), m), *tint)


def build_scenes(tag, tods=('day', 'afternoon', 'night'), out='/home/claude/sfgame/out'):
    """Returns ({tod: scne file}, parts, extra, report-by-tod)."""
    os.makedirs(out, exist_ok=True)
    orig = open(MD.SOURCE, 'rb').read()
    sc0 = apf_scene.parse_scene_system_part(orig, outer_index=248, inner_index=0)
    base = bytearray(orig)
    rt = retarget(base, sc0)
    rt += [('material_copy',) + x for x in copy_materials(base)]
    base = bytes(base)
    sc = apf_scene.parse_scene_system_part(base, outer_index=248, inner_index=0)
    parts, extra = SG.build(verbose=False)
    banks, sb = extra['banks'], extra['scoreboard']
    SS.setup(parts, banks, key=tag)
    mats = MD.material_setup()
    files, summary = {}, {}
    for tod in tods:
        lit = (lambda tt: (lambda P_, N_, g_=None: SS.lm_uv(P_, N_, tt, group=g_)))(tod)
        buf, report, touched, node_by = fill_scene(base, sc, parts, MD.GROUPS, mats, lit)
        finish(buf, base, sc, node_by, touched, banks, sb, report, extra['p'].get('_SB_DIGITS'))
        set_tints(buf, mats)
        new = bytes(buf)
        assert len(new) == len(orig)
        assert not apf_scene.parse_scene_system_part(new, outer_index=248, inner_index=0)['portme']
        fn = f'{out}/soldier_{tag}_{tod}.scne.bin'
        open(fn, 'wb').write(new)
        by = {}
        for e in report:
            if 'material' in e:
                by.setdefault(e['group'], [0, 0, 0]); by[e['group']][0] += 1; by[e['group']][1] += e['vertices']; by[e['group']][2] += e['window']
        json.dump({'tod': tod, 'retarget': rt, 'edits': report}, open(f'{out}/soldier_{tag}_{tod}_edits.json', 'w'), indent=1, default=str)
        files[tod] = fn; summary[tod] = by
        print(tod, fn, hashlib.md5(new).hexdigest()[:8], flush=True)
    return files, parts, extra, summary, mats


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--tag', required=True)
    ap.add_argument('--tods', default='day,afternoon,night')
    A = ap.parse_args()
    files, parts, extra, summary, mats = build_scenes(A.tag, A.tods.split(','))
    for tod, by in summary.items():
        for g, (nd, v, w) in by.items():
            print(f'  {tod:9s} {g:12s} draws {nd:3d} vertices {v:6d} / windows {w:6d}')


if __name__ == '__main__':
    main()
