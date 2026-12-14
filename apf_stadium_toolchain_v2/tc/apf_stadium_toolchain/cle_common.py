"""Write the Cleveland model into the outer-14 stadium SCNE (replacing Firebird)."""
import sys, json, hashlib
import numpy as np
sys.path.insert(0, 'tools'); sys.path.insert(0, '.')
from apf_scne_mesh_writer import ScenePart, NewMesh, read_node_mesh, triangles_to_strip
import apf_scene
import cleveland_model as cm
from render_cle import build

orig = open('o14/part-00.bin', 'rb').read()
sp = ScenePart(orig)
name = {n['name']: n['index'] for n in sp.scene['nodes']}

# node -> (template node, [part keys])
PLAN = {
    'Base_stadium':     ('Base_stadium',     ['concrete', 'roof', 'padwall', 'concrete_light']),
    'upper_seats':      ('upper_seats',      ['seat_red']),
    'middle_seats':     ('middle_seats',     ['seat_blue']),
    'Lux_box_fronts':   ('Lux_box_fronts',   ['glass']),
    'pCube1164':        ('pCube1164',        ['metal']),
    'polySurface21154': ('polySurface21154', ['lights', 'scoreboard', 'ads']),
    'polySurface20554': ('warnig_track',     ['dirt']),
}
KEEP = {'warnig_track', 'playclock3'}
KEEP |= {n['name'] for n in sp.scene['nodes'] if any(t in n['name'] for t in ('emitter', 'flag_', 'flameburst'))}



def tangents(P, UV, T):
    tan = np.zeros((len(P), 4)); tan[:, 3] = 1.0
    for a, b, c in T:
        e1, e2 = P[b] - P[a], P[c] - P[a]
        du1, dv1 = UV[b] - UV[a]
        du2, dv2 = UV[c] - UV[a]
        det = du1 * dv2 - du2 * dv1
        if abs(det) < 1e-12:
            continue
        t = (e1 * dv2 - e2 * dv1) / det
        ln = np.linalg.norm(t)
        if ln > 1e-9:
            tan[[a, b, c], :3] = t / ln
    tan[np.linalg.norm(tan[:, :3], axis=1) < 1e-9, 0] = 1.0
    return tan




MAX_V, MAX_I = 12000, 30000


def batches(tl, cap_v, cap_i, room_fn=None, stride=32):
    cur = 0
    while cur < len(tl):
        cv = cap_v
        if room_fn:
            room = room_fn()
            if room >= 64 * 1024:
                cv = min(cv, room // (stride + 6))
        verts, b, j = {}, [], cur
        while j < len(tl):
            mat, t = tl[j]
            new = [v for v in t if v not in verts]
            if len(verts) + len(new) > cv or 4 * (len(b) + 1) > cap_i:
                break
            for v in new:
                verts[v] = len(verts)
            b.append((mat, [verts[v] for v in t]))
            j += 1
        cur = j
        yield verts, b




import struct
ANIMATED = {'firebird_anim', 'Bird', 'group417', 'polySurface20693'}


def collapse(sp, idx):
    """Hide a node without touching its mesh structure: every POSITION -> one point below the field."""
    n = sp.node(idx); m = n['meshes'][0]; st = m['streams'][0]
    pos = [dcl for dcl in n['vertex_declarations'] if dcl['indexed_semantic'] == 'POSITION0'][0]
    assert pos['format_name'] == 'float32x3'
    pt = struct.pack('>3f', cm.FIELD_X, -5000.0, 0.0)
    for v in range(m['vertex_count']):
        o = st['start'] + v * st['stride'] + pos['byte_offset']
        sp.buf[o:o + 12] = pt
