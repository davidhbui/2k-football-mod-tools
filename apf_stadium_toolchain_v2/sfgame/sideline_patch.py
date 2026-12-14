"""SF66 (user: remove the tarp rolls from the field): the two rolled tarps lying at the corners of one end zone come
from the shared sideline prop set the stadium uses (sideline_{warm,cold}_NN.iff, NN = stadium record byte +16).
Metro is switched from set 4 to set 6 (shared only with the Beasts' Wolfram & Hart Coliseum) and in set 6's warm and
cold packages the rolls are hidden: every vertex of the roll draw (sideline_endzone_south, one draw: two rolls of
136 + 34 vertices) and of the roll shadows in sideline_endzone_south_shadow (the shadow pieces inside the rolls'
footprints) is moved onto one point, so all their triangles are degenerate and nothing is drawn.  Part lengths unchanged.
"""
import sys, json, struct, hashlib, collections
import numpy as np
sys.path.insert(0, '/home/claude/tc/apf_stadium_toolchain/tools')
import apf_scene
from apf_scne_mesh_writer import expand_strip

SCAN = '/mnt/user-data/uploads/APF Stadiums/Stadium Kit/scan/'
SETS = {'sideline_warm_06': 0x9803254f, 'sideline_cold_06': 0xe3a8207d}
# SF87 (user: "remove these tarps from all fields"): every sideline set that has tarp rolls (00-09, warm + cold;
# set 10 = practice has none).  Ids from Export Sideline Sets.bat (CRC32 of the package file names).
ALL_SETS = {'sideline_warm_00': 0x1743d0ef, 'sideline_warm_01': 0x2a23f95f, 'sideline_warm_02': 0x6d83838f,
            'sideline_warm_03': 0x50e3aa3f, 'sideline_warm_04': 0xe2c3762f, 'sideline_warm_05': 0xdfa35f9f,
            'sideline_warm_06': 0x9803254f, 'sideline_warm_07': 0xa5630cff, 'sideline_warm_08': 0x27339b2e,
            'sideline_warm_09': 0x1a53b29e,
            'sideline_cold_00': 0x6ce8d5dd, 'sideline_cold_01': 0x5188fc6d, 'sideline_cold_02': 0x162886bd,
            'sideline_cold_03': 0x2b48af0d, 'sideline_cold_04': 0x9968731d, 'sideline_cold_05': 0xa4085aad,
            'sideline_cold_06': 0xe3a8207d, 'sideline_cold_07': 0xdec809cd, 'sideline_cold_08': 0x5c989e1c,
            'sideline_cold_09': 0x61f8b7ac}
ROLL_NODE, SHADOW_NODE = 'sideline_endzone_south', 'sideline_endzone_south_shadow'


def sha(b):
    return hashlib.sha256(b).hexdigest()


def tris_of(d, n, k):
    idx = struct.unpack_from(f">{n['index_count']}H", d, n['index_offset'])
    w = struct.unpack_from('>12I', d, n['draw_record_offset'] + k * 0x30)
    t = np.array([x for x in expand_strip(list(idx[w[1]:w[1] + w[2]])) if len(set(x)) == 3], int).reshape(-1, 3)
    return t, w


def components(t):
    par = {}
    def f(a):
        par.setdefault(a, a)
        while par[a] != a:
            par[a] = par[par[a]]; a = par[a]
        return a
    for a, b, c in t:
        par[f(a)] = f(b); par[f(b)] = f(c)
    g = collections.defaultdict(list)
    for v in np.unique(t):
        g[f(v)].append(int(v))
    return list(g.values())


def patch(name):
    d0 = open(SCAN + name + '/sideline.SCNE.part0.bin', 'rb').read()
    buf = bytearray(d0)
    sc = apf_scene.parse_scene_system_part(d0, outer_index=0, inner_index=0, capture_geometry=True)
    nodes = {n['name']: n for n in sc['nodes']}
    rep = {'set': name}
    # roll draw: the one whose objects are ~9-10 m long cylinders up to 1.7 m high at the end-zone corners
    n = nodes[ROLL_NODE]
    P = np.array(n['meshes'][0]['_geometry']['positions']) / 100
    roll_k, boxes = None, []
    for k in range(n['draw_record_count']):
        t, w = tris_of(d0, n, k)
        comps = components(t)
        big = [c for c in comps if len(c) >= 100]
        if len(big) == 2 and all(1.5 < np.ptp(P[c][:, 1]) < 1.9 and np.hypot(np.ptp(P[c][:, 0]), np.ptp(P[c][:, 2])) > 7 for c in big):
            roll_k = k
            boxes = [(P[c][:, 0].min() - 0.3, P[c][:, 0].max() + 0.3, P[c][:, 2].min() - 0.3, P[c][:, 2].max() + 0.3) for c in big]
            roll_vs = sorted({int(v) for v in np.unique(t)})
            break
    assert roll_k is not None, 'roll draw not found'
    # its vertices must belong to this draw only
    for k in range(n['draw_record_count']):
        if k == roll_k:
            continue
        t, _ = tris_of(d0, n, k)
        assert not set(np.unique(t).tolist()) & set(roll_vs), ('shared vertices', k)
    hidden = {ROLL_NODE: (roll_k, len(roll_vs))}
    def collapse(node, vs):
        st = node['meshes'][0]['streams'][0]
        po = [x for x in node['vertex_declarations'] if x['indexed_semantic'] == 'POSITION0'][0]['byte_offset']
        assert [x for x in node['vertex_declarations'] if x['indexed_semantic'] == 'POSITION0'][0]['format_name'] == 'float32x3'
        o0 = st['start'] + vs[0] * st['stride'] + po
        p0 = bytes(buf[o0:o0 + 12])
        for v in vs:
            o = st['start'] + v * st['stride'] + po
            buf[o:o + 12] = p0
    collapse(n, roll_vs)
    # shadow pieces inside the roll footprints
    ns = nodes[SHADOW_NODE]
    Ps = np.array(ns['meshes'][0]['_geometry']['positions']) / 100
    t, _ = tris_of(d0, ns, 0)
    sv = []
    for c in components(t):
        q = Ps[c]
        cx, cz = q[:, 0].mean(), q[:, 2].mean()
        if any(x0 <= cx <= x1 and z0 <= cz <= z1 for x0, x1, z0, z1 in boxes):
            sv += c
    collapse(ns, sorted(sv))
    hidden[SHADOW_NODE] = (0, len(sv))
    rep['hidden'] = hidden
    rep['roll_boxes_m'] = [[round(float(x), 1) for x in b] for b in boxes]
    new = bytes(buf)
    assert len(new) == len(d0)
    ch = np.nonzero(np.frombuffer(d0, np.uint8) != np.frombuffer(new, np.uint8))[0]
    rep['changed_bytes'] = int(len(ch))
    return d0, new, rep


def build(tag, out):
    import os
    res = []
    for name, nid in SETS.items():
        d0, new, rep = patch(name)
        fn = f'{out}/soldier_{name}_{tag}.scne.bin'
        open(fn, 'wb').write(new)
        rec = {'schema': 'apf2k8_stadium_scne_replacement/v1', 'outer_name_id': f'0x{nid:08x}', 'inner_name': 'sideline',
               'inner_type': 'SCNE', 'source_part_sha256': sha(d0), 'source_part_length': len(d0),
               'new_part_file': os.path.basename(fn), 'new_part_sha256': sha(new), 'new_part_length': len(new),
               'description': f'{name} without the two rolled tarps at the end-zone corners (Soldier Field {tag.upper()}; '
                              f'Metro uses set 6 from this build; only Wolfram & Hart Coliseum shares it)',
               'look_for': 'No tarp rolls at the end-zone corners.', 'extra_parts': []}
        rfn = f'{out}/soldier_{name}_{tag}.json'
        json.dump(rec, open(rfn, 'w'), indent=1)
        res.append((rfn, rep))
    return res


ROSTER_SRC = '/mnt/user-data/uploads/APF Stadiums/Stadium Kit/soldier_roster_sf40.rost.bin'
ROSTER_SRC_SHA = '29aa0a80ab419c753853e536d9a355fb98085d807f4ef7af664d341d62aa2b3c'   # the stock roster part
METRO_REC = 752676 + 36 * 29 - 12                                                       # generic05 = Metro Stadium


def roster(tag, out):
    """SF40 roster (WM80 + Metro in Chicago) + Metro's sideline set byte (+16) 4 -> 6."""
    import os
    r = bytearray(open(ROSTER_SRC, 'rb').read())
    assert r[METRO_REC + 16] == 4, r[METRO_REC + 16]
    r[METRO_REC + 16] = 6
    fn = f'{out}/soldier_roster_{tag}.rost.bin'
    open(fn, 'wb').write(bytes(r))
    rec = {'schema': 'apf2k8_stadium_scne_replacement/v1', 'outer_name_id': '0xbceffd46', 'inner_name': 'roster',
           'inner_type': 'ROST', 'source_part_sha256': ROSTER_SRC_SHA, 'source_part_length': len(r),
           'new_part_file': os.path.basename(fn), 'new_part_sha256': sha(bytes(r)), 'new_part_length': len(r),
           'description': 'Stadium table: Landmark byte 4 -> 9 (WM80, unchanged) + Metro Stadium in Chicago (SF40) + '
                          f'Metro\'s sideline prop set 4 -> 6 ({tag.upper()}: set 6 has its tarp rolls removed)',
           'look_for': 'Soldier Field (Metro) with set 6 sidelines and no tarp rolls.', 'extra_parts': []}
    rfn = f'{out}/soldier_roster_{tag}.json'
    json.dump(rec, open(rfn, 'w'), indent=1)
    return rfn


if __name__ == '__main__':
    for nm in SETS:
        print(json.dumps(patch(nm)[2]))


# ---------------- SF87: tarp rolls out of every set
def _roll_like(q):
    """a tarp roll piece: lies on the ground, 1.2-2.2 m tall, more than 6 m long (cylinder 136 verts + cap 34)"""
    h = np.ptp(q[:, 1]); L = np.hypot(np.ptp(q[:, 0]), np.ptp(q[:, 2]))
    return 1.2 < h < 2.2 and L > 6.0 and q[:, 1].min() < 0.3


def patch_all_rolls(name):
    """Find every draw (any node) made only of tarp-roll pieces, collapse its vertices onto one point, and the
    roll shadows (node + '_shadow') inside the roll footprints.  Asserts the roll vertices are used by no other draw."""
    d0 = open(SCAN + name + '/sideline.SCNE.part0.bin', 'rb').read()
    buf = bytearray(d0)
    sc = apf_scene.parse_scene_system_part(d0, outer_index=0, inner_index=0, capture_geometry=True)
    nodes = {n['name']: n for n in sc['nodes']}
    def collapse(node, vs):
        st = node['meshes'][0]['streams'][0]
        dec = [x for x in node['vertex_declarations'] if x['indexed_semantic'] == 'POSITION0'][0]
        assert dec['format_name'] == 'float32x3'
        o0 = st['start'] + vs[0] * st['stride'] + dec['byte_offset']
        p0 = bytes(buf[o0:o0 + 12])
        for v in vs:
            o = st['start'] + v * st['stride'] + dec['byte_offset']
            buf[o:o + 12] = p0
    rep = {'set': name, 'rolls': [], 'shadows': []}
    for nm, n in nodes.items():
        if nm.endswith('_shadow') or not n['meshes'] or '_geometry' not in n['meshes'][0] or not n['index_count']:
            continue
        P = np.array(n['meshes'][0]['_geometry']['positions']) / 100
        per = [tris_of(d0, n, k)[0] for k in range(n['draw_record_count'])]
        for k, t in enumerate(per):
            if not len(t):
                continue
            comps = components(t)
            if not comps or not all(len(c) >= 30 and _roll_like(P[c]) for c in comps):
                continue
            vs = sorted({int(v) for v in np.unique(t)})
            for k2, t2 in enumerate(per):
                if k2 != k and len(t2):
                    assert not set(np.unique(t2).tolist()) & set(vs), (name, nm, k, 'shared with', k2)
            boxes = [(P[c][:, 0].min() - 0.3, P[c][:, 0].max() + 0.3, P[c][:, 2].min() - 0.3, P[c][:, 2].max() + 0.3) for c in comps]
            collapse(n, vs)
            rep['rolls'].append({'node': nm, 'draw': k, 'pieces': len(comps), 'vertices': len(vs),
                                 'centres_m': [[round(float(P[c][:, 0].mean()), 1), round(float(P[c][:, 2].mean()), 1)] for c in comps]})
            ns = nodes.get(nm + '_shadow')
            if ns is None or not ns['index_count']:
                continue
            Ps = np.array(ns['meshes'][0]['_geometry']['positions']) / 100
            sv = []
            for ks in range(ns['draw_record_count']):
                ts, _ = tris_of(d0, ns, ks)
                for c in components(ts) if len(ts) else []:
                    q = Ps[c]; cx, cz = q[:, 0].mean(), q[:, 2].mean()
                    if any(x0 <= cx <= x1 and z0 <= cz <= z1 for x0, x1, z0, z1 in boxes):
                        sv += c
            if sv:
                collapse(ns, sorted(set(sv)))
                rep['shadows'].append({'node': ns['name'], 'vertices': len(set(sv))})
    assert rep['rolls'], (name, 'no tarp rolls found')
    new = bytes(buf)
    assert len(new) == len(d0)
    rep['changed_bytes'] = int((np.frombuffer(d0, np.uint8) != np.frombuffer(new, np.uint8)).sum())
    return d0, new, rep


def build_notarps(out):
    """SF87: tag-free recipes sideline_notarps_{warm,cold}_NN.json (+ .scne.bin) for all 20 sets -> out/."""
    import os
    os.makedirs(out, exist_ok=True)
    res = []
    for name, nid in ALL_SETS.items():
        d0, new, rep = patch_all_rolls(name)
        stem = name.replace('sideline_', 'sideline_notarps_')
        fn = f'{out}/{stem}.scne.bin'
        open(fn, 'wb').write(new)
        rec = {'schema': 'apf2k8_stadium_scne_replacement/v1', 'outer_name_id': f'0x{nid:08x}', 'inner_name': 'sideline',
               'inner_type': 'SCNE', 'source_part_sha256': sha(d0), 'source_part_length': len(d0),
               'new_part_file': os.path.basename(fn), 'new_part_sha256': sha(new), 'new_part_length': len(new),
               'description': f'{name} without its rolled tarps (all fields, SF87): '
                              + '; '.join(f"{r['node']} draw {r['draw']} ({r['pieces']} pieces)" for r in rep['rolls']),
               'look_for': 'No tarp rolls on the field (any stadium using this set).', 'extra_parts': []}
        rfn = f'{out}/{stem}.json'
        json.dump(rec, open(rfn, 'w'), indent=1)
        res.append((rfn, rep))
    return res
