"""SB1: ESPN-style restyle of the APF bottom scorebug (global.iff scorebug_bottombar / infobar / statbar).

In place only: same vertex counts, same texture sizes/formats.  Text (abbreviations, scores, down, spot,
quarter, clocks) is drawn by the game at fixed spots, so every window stays where it is.
  - bar body: red gradient -> charcoal gradient (tex 0), stat/info banners the same
  - windows (tex 2): white rounded box, tinted per window by vertex colour
      scores: hidden (digits sit on the charcoal like ESPN), down & distance: ESPN red,
      spot: dark grey, game clock / play clock: near black
  - timeout pips (tex 3/4): round dots -> short horizontal dashes
  - bottom line (mesh_bar): yellow/white -> red accent, same fades
"""
import struct
import numpy as np
from PIL import Image, ImageDraw, ImageFilter

RED = (0.80, 0.06, 0.12)
WIN_TINT = {            # x-range of each window (game units) -> RGBA vertex colour
    'score1': ((-217.0, -184.0), (1, 1, 1, 0)),
    'down':   ((-76.0, 22.0), RED + (1,)),
    'spot':   ((23.0, 96.0), (0.20, 0.20, 0.22, 1)),
    'clock':  ((124.0, 175.0), (0.08, 0.08, 0.09, 1)),
    'pclock': ((176.0, 206.0), (0.08, 0.08, 0.09, 1)),
}
SCORE2_TINT = (1, 1, 1, 0)
BAR_BODY = (0.22, 0.22, 0.245, 1)     # charcoal body (x < 205)
BAR_END = (0.92, 0.06, 0.11, 1)       # red end panel behind the 2K logo (x > 213), like ESPN's team-colour end
BAR_DIV = (0.06, 0.06, 0.06, 1)       # thin divider between them
LINE_RGB = RED


def charcoal(img, accent_min_r=215, accent_min_g=70):
    """Red gradient art -> charcoal: brightness from the red channel; the pink top highlight -> red accent."""
    a = np.asarray(img.convert('RGBA')).astype(np.float32)
    R, G = a[..., 0], a[..., 1]
    g = 6 + R * 0.30
    out = np.stack([g, g * 1.01, g * 1.07, a[..., 3]], -1)
    acc = (R >= accent_min_r) & (G >= accent_min_g) & (G < 200)
    out[acc, 0], out[acc, 1], out[acc, 2] = 205, 18, 32
    return Image.fromarray(out.clip(0, 255).astype(np.uint8), 'RGBA')


def bar_tex(img):
    """Stock red bar -> neutral grey gradient (brightness from the red channel); vertex colour tints it."""
    a = np.asarray(img.convert('RGBA')).astype(np.float32)
    g = np.minimum(255, 70 + a[..., 0] * 1.1)
    return Image.fromarray(np.stack([g, g, g, a[..., 3]], -1).clip(0, 255).astype(np.uint8), 'RGBA')


def window_tex(W=64, H=64):
    """White rounded box over the stock box's footprint (u 0.09..0.91, v 0.075..0.937), soft vertical sheen."""
    S = 4
    m = Image.new('L', (W * S, H * S), 0)
    ImageDraw.Draw(m).rounded_rectangle([int(0.094 * W * S), int(0.09 * H * S), int(0.906 * W * S) - 1, int(0.92 * H * S) - 1],
                                        radius=int(0.11 * W * S), fill=255)
    m = m.resize((W, H), Image.LANCZOS)
    y = np.linspace(0, 1, H)[:, None]
    lum = (1.0 - 0.18 * y) * np.ones((1, W))        # top 1.0 -> bottom 0.82
    rgb = (lum * 255).astype(np.uint8)
    return Image.merge('RGBA', [Image.fromarray(rgb)] * 3 + [m])


def dash_tex(size, alpha=1.0):
    S = 8
    m = Image.new('L', (size * S, size * S), 0)
    ImageDraw.Draw(m).rounded_rectangle([int(0.08 * size * S), int(0.36 * size * S), int(0.92 * size * S), int(0.64 * size * S)],
                                        radius=int(0.14 * size * S), fill=int(255 * alpha))
    m = m.resize((size, size), Image.LANCZOS)
    w = Image.new('L', (size, size), 255)
    return Image.merge('RGBA', [w, w, w, m])


def recolor_vertices(d0, nodes):
    """Vertex colours (TEXCOORD5 float4) for windows and the bottom line; returns new part-0 bytes."""
    out = bytearray(d0)
    for n in nodes:
        dec = n['dec']; S = n['stride']; co = dec['TEXCOORD5']['byte_offset']
        def put(i, rgba):
            struct.pack_into('>4f', out, n['start'] + i * S + co, *rgba)
        if n['name'] == 'mesh_windows':
            for i, (x, _) in enumerate(n['P'][:, :2]):
                for k, ((x0, x1), c) in WIN_TINT.items():
                    if x0 <= x <= x1:
                        put(i, c); break
                else:
                    raise ValueError(f'window vertex at x={x} unassigned')
        elif n['name'] == 'mesh_redbar':
            for i, (x, _) in enumerate(n['P'][:, :2]):
                same = n['P'][:, 0][(i // 4) * 4:(i // 4) * 4 + 4]
                lo, hi = same.min(), same.max()
                put(i, BAR_BODY if hi < 206 and lo < 0 else (BAR_END if x > 300 else BAR_BODY) if lo > 212 else BAR_DIV)   # end: charcoal -> red sweep
        elif n['name'] == 'mesh_windows1':
            for i in range(len(n['P'])): put(i, SCORE2_TINT)
        elif n['name'] == 'mesh_bar':
            for i in range(len(n['P'])):
                c = n['C'][i]; k = max(c[0], c[1], c[2])          # keep the stock fade strength
                put(i, (LINE_RGB[0] * k, LINE_RGB[1] * k, LINE_RGB[2] * k, c[3]))
    return bytes(out)


def swaps(rec, blocks):
    """global.iff part swaps for SB1 (bottom bar scene + its texture block, info/stat banner textures)."""
    import sys
    from pathlib import Path
    here = Path(__file__).resolve().parent
    sys.path[:0] = [str(here), str(here.parents[1] / 'tc' / 'apf_stadium_toolchain'), str(here.parents[1] / 'tc' / 'apf_stadium_toolchain' / 'tools')]
    import apf_scene, extmat, sb_tex as ST
    def part(name, i):
        f = [x for x in rec.files if x.name == name and x.type_name == 'SCNE'][0]
        p = f.parts[i]
        return bytes(blocks[p.block_index][p.offset:p.offset + p.length])
    sw, rep = {}, {}
    d0, d1 = part('scorebug_bottombar', 0), part('scorebug_bottombar', 1)
    nds = _nodes(d0, apf_scene, extmat)
    new0 = recolor_vertices(d0, nds)
    b = d1
    b = ST.put(b, d0, 0, bar_tex(ST.get(d1, d0, 0)))
    b = ST.put(b, d0, 2, window_tex())
    b = ST.put(b, d0, 3, dash_tex(16, 0.35))
    b = ST.put(b, d0, 4, dash_tex(32))
    assert len(new0) == len(d0) and len(b) == len(d1)
    sw[('scorebug_bottombar', 'SCNE', 0)] = new0
    sw[('scorebug_bottombar', 'SCNE', 1)] = b
    rep['bottombar_bytes_changed'] = (sum(x != y for x, y in zip(new0, d0)), sum(x != y for x, y in zip(b, d1)))
    for nm in ('scorebug_infobar', 'scorebug_statbar'):
        s0, s1 = part(nm, 0), part(nm, 1)
        nb = ST.put(s1, s0, 0, charcoal(ST.get(s1, s0, 0)))
        assert len(nb) == len(s1)
        sw[(nm, 'SCNE', 1)] = nb
    return sw, rep


def _nodes(d0, apf_scene, extmat):
    sc = apf_scene.parse_scene_system_part(d0, outer_index=0, inner_index=0, capture_geometry=True)
    out = []
    for n in sc['nodes']:
        if not n['meshes']:
            continue
        m = n['meshes'][0]; st = m['streams'][0]; V = m['vertex_count']; S = st['stride']
        dec = {x['indexed_semantic']: x for x in n['vertex_declarations']}
        if 'TEXCOORD5' not in dec:
            continue
        raw = np.frombuffer(d0, np.uint8, V * S, st['start']).reshape(V, S)
        g = lambda k, nb, dt: np.ascontiguousarray(raw[:, dec[k]['byte_offset']:dec[k]['byte_offset'] + nb]).view(dt).astype(float)
        out.append(dict(name=n['name'], P=g('POSITION0', 12, '>f4'), C=g('TEXCOORD5', 16, '>f4'), stride=S, start=st['start'], dec=dec))
    return out
