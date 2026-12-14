"""GS9: fit Federals' ground_aovis texel size (README section 6, rule 5): its own stands along its own sun vs its own c1."""
import sys, struct
from pathlib import Path
import numpy as np
from PIL import Image, ImageDraw
HERE = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(HERE.parent / 'tc' / 'apf_stadium_toolchain' / 'tools'), str(HERE.parent / 'tc' / 'apf_stadium_toolchain'), str(HERE)]
import apf_scene
from apf_scne_mesh_writer import expand_strip
from aovis_decode import decode_dxn
SCAN = Path('/tmp/gs/scan')


def donor_tris():
    buf = (SCAN / 'outer_0445' / 'stadium.SCNE.part0.bin').read_bytes()
    sc = apf_scene.parse_scene_system_part(buf, outer_index=0, inner_index=0)
    T = []
    for n in sc['nodes']:
        if not n['meshes'] or (n.get('hierarchy') or {}).get('count', 1) != 1:
            continue
        st = n['meshes'][0]['streams'][0]
        d = [x for x in n['vertex_declarations'] if x['indexed_semantic'] == 'POSITION0'][0]
        if d['format_name'] != 'float32x3':
            continue
        V = n['meshes'][0]['vertex_count']
        raw = np.frombuffer(buf, np.uint8, V * st['stride'], st['start']).reshape(V, st['stride'])
        P = np.ascontiguousarray(raw[:, d['byte_offset']:d['byte_offset'] + 12]).view('>f4').astype(float)
        idx = struct.unpack_from(f">{n['index_count']}H", buf, n['index_offset'])
        for k in range(n['draw_record_count']):
            w = struct.unpack_from('>12I', buf, n['draw_record_offset'] + k * 0x30)
            t = np.array([x for x in expand_strip(list(idx[w[1]:w[1] + w[2]])) if len(set(x)) == 3], int).reshape(-1, 3)
            t = t[(t < V).all(1)]
            if len(t):
                T.append(P[t])
    return np.concatenate(T)


def shadow(T, L, S, N=1024, flipx=False, flipz=False):
    keep = (T[..., 1] > 30).any(1); T = T[keep]
    t = T[..., 1] / L[1]; G = T - t[..., None] * L
    gx = -G[..., 0] if flipx else G[..., 0]; gz = -G[..., 2] if flipz else G[..., 2]
    im = Image.new('L', (N, N), 0); dr = ImageDraw.Draw(im)
    for a, b in zip(gx / S + N / 2, gz / S + N / 2):
        dr.polygon(list(zip(a, b)), fill=255)
    return np.asarray(im) > 128


if __name__ == '__main__':
    T = donor_tris(); print('donor tris', len(T), 'extent', T.reshape(-1, 3).min(0).round(), T.reshape(-1, 3).max(0).round())
    for tod, row in (('day', '0445'), ('afternoon', '1001')):
        meta = (SCAN / f'outer_{row}' / 'ground_aovis.TXTR.part0.bin').read_bytes()
        c0, c1 = decode_dxn(meta, (SCAN / f'outer_{row}' / 'ground_aovis.TXTR.part1.bin').read_bytes())
        L = np.array(struct.unpack_from('>3f', (SCAN / f'outer_{row}' / 'dry.StdS.part0.bin').read_bytes(), 0x10))
        floor = c0 < 20
        sh = (c1 > 64) & floor
        print(tod, 'sun', L.round(3), 'floor frac', floor.mean().round(3), 'shadow in floor', sh[floor].mean().round(3))
        Image.fromarray(np.hstack([c0, c1]).astype(np.uint8)).save(f'/tmp/gs/fed_ground_{tod}.png')
        best = []
        for fx in (False, True):
            for fz in (False, True):
                for S in np.arange(17.0, 20.01, 0.25):
                    m = shadow(T, L, S, flipx=fx, flipz=fz)
                    mis = ((m != sh) & floor).sum()
                    best.append((mis, round(S, 2), fx, fz))
        best.sort(); print(tod, best[:5])
