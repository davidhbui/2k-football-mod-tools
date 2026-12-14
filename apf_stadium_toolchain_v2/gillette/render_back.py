"""Render-back check: draw every live triangle of a built stadium SCNE (positions read back from the bytes).
Filled groups in flat model colours, kept donor nodes (lights, screens, effects) in orange.  No game art."""
import sys, struct, json
from pathlib import Path
import numpy as np
import matplotlib; matplotlib.use('Agg'); import matplotlib.pyplot as plt
from mpl_toolkits.mplot3d.art3d import Poly3DCollection
HERE = Path(__file__).resolve().parent
sys.path[:0] = [str(HERE.parent / 'tc' / 'apf_stadium_toolchain' / 'tools'), str(HERE)]
import apf_scene
from apf_scne_mesh_writer import expand_strip
import federals_donor as MD

def tris(buf, sc):
    out = []
    for n in sc['nodes']:
        if not n['meshes']: continue
        st = n['meshes'][0]['streams'][0]
        po = [d for d in n['vertex_declarations'] if d['indexed_semantic'] == 'POSITION0'][0]['byte_offset']
        idx = struct.unpack_from(f">{n['index_count']}H", buf, n['index_offset'])
        for k in range(n['draw_record_count']):
            w = struct.unpack_from('>12I', buf, n['draw_record_offset'] + k * 0x30)
            for t in expand_strip(list(idx[w[1]:w[1] + w[2]])):
                if len(set(t)) < 3: continue
                P = np.array([struct.unpack_from('>3f', buf, st['start'] + v * st['stride'] + po) for v in t]) / 100
                if (P[:, 1] < -40).any(): continue
                out.append((n['name'], w[8], P))
    return out

def main(scne, edits, png):
    buf = Path(scne).read_bytes()
    sc = apf_scene.parse_scene_system_part(buf, outer_index=0, inner_index=0)
    E = json.loads(Path(edits).read_text())
    col = {int(m): i['group'] for m, i in E['materials'].items()}
    hexc = lambda h: np.array([int(h[i:i+2], 16) for i in (1, 3, 5)]) / 255
    T = tris(buf, sc)
    L = np.array([0.4, 0.8, -0.45]); L /= np.linalg.norm(L)
    fig = plt.figure(figsize=(18, 6.5))
    for vi, (el, az) in enumerate(((25, -60), (12, 200), (60, -90))):
        ax = fig.add_subplot(1, 3, vi + 1, projection='3d')
        polys, cols = [], []
        for name, mat, P in T:
            g = col.get(mat)
            c = hexc(MD.HEX[g]) if g else np.array([1.0, 0.55, 0.1])
            n = np.cross(P[1] - P[0], P[2] - P[0]); n /= np.linalg.norm(n) + 1e-9
            polys.append(P[:, [0, 2, 1]]); cols.append(np.clip(c * (0.45 + 0.55 * max(0, n @ L)), 0, 1))
        ax.add_collection3d(Poly3DCollection(polys, facecolors=cols, linewidths=0))
        ax.add_collection3d(Poly3DCollection([[(-26.7,-54.9,0),(26.7,-54.9,0),(26.7,54.9,0),(-26.7,54.9,0)]], facecolors=[(0.25,0.5,0.25)]))
        ax.set_xlim(150, -150); ax.set_ylim(-150, 150); ax.set_zlim(0, 100); ax.set_box_aspect((300, 300, 100))
        ax.view_init(el, az); ax.set_axis_off()
    fig.suptitle(f'{Path(scne).name}: {len(T)} live triangles read back (orange = kept donor lights / screens / effects)')
    fig.tight_layout(); fig.savefig(png, dpi=90)
    print(len(T), 'triangles')

if __name__ == '__main__':
    main(*sys.argv[1:4])
