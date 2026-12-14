"""Changed bytes of a Soldier/Metro SCNE that fall outside the regions the writer may touch."""
import sys, struct, numpy as np
sys.path.insert(0, '/home/claude/tc/apf_stadium_toolchain'); sys.path.insert(0, '/home/claude/tc/apf_stadium_toolchain/tools')
import apf_scene
import metro_donor as MD
orig = open(MD.SOURCE, 'rb').read()
new = open(sys.argv[1], 'rb').read()
sc = apf_scene.parse_scene_system_part(orig, outer_index=0, inner_index=0)
a = np.frombuffer(orig, np.uint8); b = np.frombuffer(new, np.uint8)
ch = np.nonzero(a != b)[0]
allow = np.zeros(len(a), bool)
for n in sc['nodes']:
    if not n['meshes']:
        continue
    st = n['meshes'][0]['streams'][0]
    keep = n['name'] in MD.KEEP and n['name'] != MD.GLOW_NODE
    if not keep:
        allow[st['start']:st['start'] + n['meshes'][0]['vertex_count'] * st['stride']] = True
        allow[n['index_offset']:n['index_offset'] + n['index_count'] * 2] = True
        allow[n['offset'] + 0x10:n['offset'] + 0x14] = True
        allow[n['offset'] + 0x30:n['offset'] + 0x3c] = True
import inplace as IP
for m in range(88):
    try:
        o = IP.material_tint_offset(orig, m); allow[o:o + 16] = True
    except AssertionError:
        pass
ft = IP.flare_table(bytearray(orig)); allow[ft[0]:ft[0] + ft[1] * 32] = True
for t, c in IP.lightbank_markers(bytearray(orig)):
    allow[t:t + 16] = True; allow[c:c + 16] = True
for s in ('jumboMarker_01Shape', 'jumboMarker_02Shape'):
    t, c = IP.marker_translation(bytearray(orig), s); allow[t:t + 16] = True; allow[c:c + 16] = True
for k in (0, 1):
    o = IP.jumbotron_section(bytearray(orig), k); allow[o:o + 12] = True
rt = []
for node, k, old, newm in MD.RETARGET:
    n = [x for x in sc['nodes'] if x['name'] == node][0]
    o = n['draw_record_offset'] + k * 0x30 + 0x20; allow[o:o + 4] = True; rt.append(o)
import soldier_inplace as SI
for a_, b_ in list(getattr(MD, 'MAT_COPY', [])) + [x[:2] for x in getattr(MD, 'STATE_COPY', [])]:
    s_, e_ = SI.material_range(orig, b_); allow[s_:e_] = True
for m_, off_, t_ in getattr(MD, 'NORMAL_SET', []):            # SF64: normal-map refs only (4 bytes each)
    s_, e_ = SI.material_range(orig, m_); allow[s_ + off_:s_ + off_ + 4] = True
for n in sc['nodes']:
    if n['name'] in getattr(MD, 'HIDE_INDEX_NODES', ()):
        allow[n['index_offset']:n['index_offset'] + n['index_count'] * 2] = True
out = ch[~allow[ch]]
print(sys.argv[1].split('/')[-1], 'changed bytes', len(ch), 'outside allowed', len(out), [hex(x) for x in out[:10]])
