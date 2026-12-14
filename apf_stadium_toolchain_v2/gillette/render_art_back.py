#!/usr/bin/env python3
"""GS5 check: read the art draws back from the BUILT scene (positions + TEXCOORD0) and the art textures back from
the BUILT texture block (decoded DXT), and paint them over the flat read-back render.  Proves UVs, orientation,
atlas packing and the DXT/tiling round trip together.  No occlusion for the art itself (it is in front)."""
from __future__ import annotations

import json
import struct
import sys
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw, ImageFont

HERE = Path(__file__).resolve().parent
sys.path[:0] = [str(HERE.parent / 'tc' / 'apf_stadium_toolchain' / 'tools'), str(HERE.parent / 'tc' / 'apf_stadium_toolchain'), str(HERE)]
import apf_scene                                     # noqa: E402
from apf_scne_mesh_writer import expand_strip        # noqa: E402
import tex_patch                                     # noqa: E402
import extmat                                        # noqa: E402
import render_views as R                             # noqa: E402
from art_map import project                          # noqa: E402

FONT = '/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf'


def art_tris(tag):
    out = HERE / 'out' / tag
    buf = (out / f'gillette_{tag}_stadium.scne.bin').read_bytes()
    blk = (out / f'gillette_{tag}_block1.bin').read_bytes()
    E = json.loads((out / f'gillette_{tag}_edits.json').read_text())
    sc = apf_scene.parse_scene_system_part(buf, outer_index=0, inner_index=0)
    MT = extmat.mat_tex(buf)
    texcache = {}
    res = []
    for e in E['edits']:
        if not str(e.get('group', '')).startswith('art'):
            continue
        n = [x for x in sc['nodes'] if x['name'] == e['node']][0]
        st = n['meshes'][0]['streams'][0]; V = n['meshes'][0]['vertex_count']
        dec = {d['indexed_semantic']: d for d in n['vertex_declarations']}
        raw = np.frombuffer(buf, np.uint8, V * st['stride'], st['start']).reshape(V, st['stride'])
        po, to = dec['POSITION0']['byte_offset'], dec['TEXCOORD0']['byte_offset']
        Pn = np.ascontiguousarray(raw[:, po:po + 12]).view('>f4').astype(float) / 100
        UV = np.ascontiguousarray(raw[:, to:to + 4]).view('>f2').astype(float)
        idx = struct.unpack_from(f">{n['index_count']}H", buf, n['index_offset'])
        w = struct.unpack_from('>12I', buf, n['draw_record_offset'] + e['draw'] * 0x30)
        t = np.array([x for x in expand_strip(list(idx[w[1]:w[1] + w[2]])) if len(set(x)) == 3], int).reshape(-1, 3)
        t = t[(t < V).all(1)]
        t = t[(Pn[t][:, :, 1] > -40).all(1)]
        tex = sorted(MT[w[8]], key=lambda x: x[1])[0][0]
        if tex not in texcache:
            texcache[tex] = tex_patch.decode(blk, buf, tex).convert('RGBA')
        for tri in t:
            res.append((Pn[tri], UV[tri], tex))
    return res, texcache


def paint(im, tris, texcache, eye, at, fov):
    W, H = im.size
    for P3, UV, tex in tris:
        pts, z = project(P3, eye, at, W, H, fov)
        if (z <= 0.5).any():
            continue
        T = texcache[tex]; tw, th = T.size
        UV = UV.copy()
        k0 = np.floor(UV[:, 0].min())                      # GS8: wrap-around (tiling) u, as the game samples
        UV[:, 0] -= k0
        reps = int(np.ceil(UV[:, 0].max())) or 1
        if reps > 1:
            Tt = Image.new('RGBA', (tw * reps, th))
            for r_ in range(reps):
                Tt.paste(T, (r_ * tw, 0))
            T = Tt
        src = np.c_[UV[:, 0] * tw, UV[:, 1] * th]
        # affine output -> input
        A = np.c_[pts, np.ones(3)]
        try:
            cx = np.linalg.solve(A, src[:, 0]); cy = np.linalg.solve(A, src[:, 1])
        except np.linalg.LinAlgError:
            continue
        warped = T.transform((W, H), Image.AFFINE, (*cx, *cy), Image.BILINEAR)
        mask = Image.new('L', (W, H), 0)
        ImageDraw.Draw(mask).polygon([tuple(p) for p in pts], fill=255)
        wa = np.asarray(warped).copy()
        wa[..., 3] = (wa[..., 3].astype(int) * np.asarray(mask) // 255).astype(np.uint8)
        wa[..., 3] = np.where(wa[..., 3] >= 128, 255, 0).astype(np.uint8)     # alpha test, as in game
        im.alpha_composite(Image.fromarray(wa, 'RGBA'))


def main(tag='gs5'):
    tris, texcache = art_tris(tag)
    out = HERE / 'out' / tag
    bt, bc = R.built_tris(out / f'gillette_{tag}_stadium.scne.bin', out / f'gillette_{tag}_edits.json', skip_mats=(62, 36, 37, 35, 53, 87))
    ft, fc = R.field_tris()
    T = np.concatenate([ft, bt]); C = np.concatenate([fc, R.shade(bt, bc)])
    views = [('South sign + banners, close', (-3, 21, -42), (0, 30.0, -80), 34),
             ('South end from midfield', (0, 3, 10), (0, 22, -80), 62),
             ('North end from midfield', (0, 3, -10), (0, 26, 91), 62),
             ('North board top, close', (0, 25, 40), (0, 41, 91), 45),
             ('Outside the north end: glass building', (16, 30, 190), (16, 30, 100), 50),
             ('Banner sheet: atlas tex 80 as built (decoded)', None, None, None)]
    W, H = 900, 520
    ims = []
    f = ImageFont.truetype(FONT, 16)
    for title, e, a, fv in views:
        if e is None:
            im = texcache[80].resize((H, H)).convert('RGBA')
            c = Image.new('RGBA', (W, H), (255, 255, 255, 255)); c.paste(im, (0, 0))
            for k, tx in enumerate((35, 38, 34)):
                sub = texcache[tx].resize((H // 3 - 6, H // 3 - 6))
                bg = Image.new('RGBA', sub.size, (120, 130, 140, 255)); bg.alpha_composite(sub)
                c.paste(bg, (H + 10, k * (H // 3)))
            im = c
        else:
            im = R.render(T, C, e, a, W, H, fv).convert('RGBA')
            sel = [t_ for t_ in tris if (t_[2] == 34) == title.startswith('Outside')]   # no z-test: only the art facing this view
            paint(im, sel, texcache, e, a, fv)
        d = ImageDraw.Draw(im); d.rectangle([0, 0, W, 22], fill=(255, 255, 255)); d.text((6, 3), title, fill=(0, 0, 0), font=f)
        ims.append(im.convert('RGB'))
    sh = Image.new('RGB', (W * 2, H * 3), 'white')
    for i, im in enumerate(ims):
        sh.paste(im, ((i % 2) * W, (i // 2) * H))
    sh.save(HERE / 'checks' / f'{tag.upper()}_art_render_back.png')
    print('art triangles', len(tris), 'textures', sorted(texcache))


if __name__ == '__main__':
    main(*(sys.argv[1:] or ['gs5']))
