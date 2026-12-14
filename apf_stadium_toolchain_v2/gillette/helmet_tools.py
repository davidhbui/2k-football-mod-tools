"""Helmet scene (global.iff / helmet_00 SCNE) helpers: triangles per node/draw, check renders."""
import sys, struct
from pathlib import Path
import numpy as np
HERE = Path(__file__).resolve().parent
sys.path[:0] = [str(HERE), str(HERE.parent / 'tc' / 'apf_stadium_toolchain' / 'tools')]
import apf_scene
from apf_scne_mesh_writer import expand_strip

MAT_COL = {0: (90, 90, 95), 1: (190, 192, 198), 2: (40, 70, 160), 3: (200, 60, 60), 4: (230, 200, 40), 5: (60, 60, 60),
           6: (220, 120, 40), 7: (120, 200, 90), 8: (200, 80, 200), 9: (80, 200, 200), 10: (150, 110, 70),
           11: (110, 80, 50), 12: (120, 160, 220), 13: (230, 230, 230), 14: (150, 110, 70)}


def scene(buf):
    return apf_scene.parse_scene_system_part(buf, outer_index=0, inner_index=0, capture_geometry=True)


def node_tris(buf, sc, names, positions=None):
    T, M = [], []
    for n in sc['nodes']:
        if n['name'] not in names or not n['meshes']:
            continue
        P = np.array(positions[n['name']] if positions else n['meshes'][0]['_geometry']['positions'])
        idx = struct.unpack_from(f">{n['index_count']}H", buf, n['index_offset'])
        for k in range(n['draw_record_count']):
            w = struct.unpack_from('>12I', buf, n['draw_record_offset'] + k * 0x30)
            t = np.array([x for x in expand_strip(list(idx[w[1]:w[1] + w[2]])) if len(set(x)) == 3], int).reshape(-1, 3)
            if len(t):
                T.append(P[t]); M += [w[8]] * len(t)
    return np.concatenate(T), np.array(M)


def sheet(tris, mats, out, title, views=None):
    import render_views as R
    from PIL import Image, ImageDraw
    views = views or [('side (left)', (60, 5, 3), (0, 5, 3)), ('front', (0, 5, 60), (0, 5, 0)),
                      ('back', (0, 8, -60), (0, 5, 0)), ('3/4 front', (42, 20, 40), (0, 4, 2))]
    cols = np.array([MAT_COL.get(int(m), (150, 150, 150)) for m in mats], float)
    C = R.shade(tris, cols)
    ims = [R.render(tris, C, e, a, W=480, H=420, fovx=40) for _, e, a in views]
    W, H = ims[0].size
    sh = Image.new('RGB', (W * len(ims), H + 24), 'white'); d = ImageDraw.Draw(sh); d.text((6, 4), title, fill='black')
    for i, (im, (nm, _, _)) in enumerate(zip(ims, views)):
        sh.paste(im, (i * W, 24)); ImageDraw.Draw(sh).text((i * W + 6, 28), nm, fill='black')
    sh.save(out)
