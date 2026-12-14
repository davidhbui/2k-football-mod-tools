"""Render helmet_00 scene nodes (shell + one cage). python3 helm_render.py out.png file [file...]"""
import sys, struct, numpy as np
sys.path[:0] = ['.', '../tc/apf_stadium_toolchain/tools']
import apf_scene, render_views as R
from apf_scne_mesh_writer import expand_strip
from PIL import Image
def nodes(d, names=('helmet_hi', 'cage_01_grp')):
    sc = apf_scene.parse_scene_system_part(d, outer_index=0, inner_index=0, capture_geometry=True)
    out = []
    for n in sc['nodes']:
        if not n['meshes'] or n['name'] not in names: continue
        m = n['meshes'][0]; st = m['streams'][0]; V = m['vertex_count']; S_ = st['stride']
        pd = [x for x in n['vertex_declarations'] if x['indexed_semantic'] == 'POSITION0'][0]
        raw = np.frombuffer(d, np.uint8, V * S_, st['start']).reshape(V, S_)
        q = np.ascontiguousarray(raw[:, pd['byte_offset']:pd['byte_offset'] + 6]).view('>i2').astype(float)
        P = np.array(pd['vector_10'][:3]) + q / 32767 * np.array(pd['vector_20'][:3])
        idx = struct.unpack_from(f">{n['index_count']}H", d, n['index_offset']); T = []
        for k in range(n['draw_record_count']):
            w = struct.unpack_from('>12I', d, n['draw_record_offset'] + k * 0x30)
            t = np.array([x for x in expand_strip(list(idx[w[1]:w[1] + w[2]])) if len(set(x)) == 3]).reshape(-1, 3)
            T.append(t[(t < V).all(1)])
        out.append((n['name'], P, np.concatenate(T)))
    return out
COL = {'helmet_hi': (200, 200, 205), 'cage_01_grp': (210, 40, 40)}
if __name__ == '__main__':
    files = sys.argv[2:]; ims = []
    for f in files:
        d = open(f, 'rb').read(); TT = []; CC = []
        for nm, P, t in nodes(d):
            TT.append(P[t]); CC.append(np.tile(np.array(COL[nm], float), (len(t), 1)))
        TT = np.concatenate(TT); CC = np.concatenate(CC)
        for e in ((60, 6, 0), (0, 6, 60), (40, 25, 40), (-40, 15, -45)):
            nn = np.cross(TT[:, 1] - TT[:, 0], TT[:, 2] - TT[:, 0]); keep = (nn * (np.asarray(e) - TT.mean(1))).sum(1) > 0
            ims.append(Image.fromarray(np.asarray(R.render(TT[keep], R.shade(TT[keep], CC[keep]), e, (0, 5, 2), 330, 330, 32))))
    c = Image.new('RGB', (1320, 330 * len(files)))
    for i, im in enumerate(ims): c.paste(im, ((i % 4) * 330, (i // 4) * 330))
    c.save(sys.argv[1])
