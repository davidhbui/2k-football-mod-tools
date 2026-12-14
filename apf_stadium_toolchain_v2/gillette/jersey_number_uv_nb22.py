#!/usr/bin/env python3
"""NB4 (user: wider jersey number area).  The player meshes (global.iff 'player' hi, 'player_lo') carry their UV
in the 4th short of NORMAL0 (u * 16384) and TANGENT0 (v * 16384) -- not a TEXCOORD stream, which is why NB3's
position edit looked like a no-op.  The number panel (last draw) spans u 0..1 across ~31 model units with the
digits laid out by the shader inside that u range.  Squeezing u about 0.5 by 1/WIDEN makes the whole number
(both digits and the gap between them) WIDEN times wider on the same panel -- no digit overlap.  Only the u
shorts of that draw change."""
from __future__ import annotations
import struct, sys
from pathlib import Path
import numpy as np
HERE = Path(__file__).resolve().parent
sys.path[:0] = [str(HERE.parent / 'tc' / 'apf_stadium_toolchain' / 'tools'), str(HERE.parent / 'tc' / 'apf_stadium_toolchain'), str(HERE)]
import apf_pkg_build as B, apf_scene  # noqa

WIDEN = 1.45        # NB6 (user: a tiny bit too wide at 1.6)
NAME_WIDEN = 1.3    # NB22 (user: 1.4 too bold for the game font; 1.2 before)
# NB7 (user photo of MAYE 10): taller numbers (about the panel centre, using its spare v room -0.1..1.1) and a
# taller name growing upward from its baseline (the plate's v runs -0.51..1.22; text bottom stays at v 1)
TALL, TALL_C = 1.0, 0.5          # NB8 (user: 1.18 cut the numbers off)
NAME_TALL, NAME_ANCHOR = 1.0, 1.0   # NB8 (user: fixed name height -- 1.4 fell off the jersey)


def patch(d, widen=WIDEN, back=1, out=None, tall=1.0, anchor=0.5):
    """back=1: the number panel (last draw); back=2: the name plate (the draw before it)."""
    out = bytearray(d) if out is None else out
    sc = apf_scene.parse_scene_system_part(d, outer_index=0, inner_index=0)
    n = [x for x in sc['nodes'] if x['meshes']][0]; m = n['meshes'][0]
    s1 = m['streams'][1]; assert s1['stride'] == 24
    w = struct.unpack_from('>12I', d, n['draw_record_offset'] + (n['draw_record_count'] - back) * 0x30)
    rep = []
    for v in range(w[5], w[5] + w[6]):
        o = s1['start'] + v * 24 + 6
        u = struct.unpack_from('>h', d, o)[0] / 16384.0
        u2 = 0.5 + (u - 0.5) / widen
        struct.pack_into('>h', out, o, int(round(u2 * 16384)))
        if tall != 1.0:
            ov = s1['start'] + v * 24 + 14
            vv = struct.unpack_from('>h', d, ov)[0] / 16384.0
            struct.pack_into('>h', out, ov, int(round((anchor + (vv - anchor) / tall) * 16384)))
        rep.append(u)
    return bytes(out), (w[8], w[6], round(min(rep), 3), round(max(rep), 3))


SLIM = 0.08          # NB10 (user: 0.15 a little too thin)
SHOULDER_DROP = 3.0  # NB12 (user: flat caps looked weird) -- uniform drop keeps the convex pad shape
# was 4.5  # NB11 (user: the shoulder tops curve up from the neck to the edge -- flatten them)
DROP = 3.0           # NB15 (user: neck extension looked wrong) -- gentler
# NB14 DROP = 5.0  # NB14: back + back collar lowered 5 cm, neck stub extended to cover
# NB13 DROP = 6.0  # NB13 (user: go for it -- lower the back, stretch the neck down)
# NB12 had DROP = 0.0  # NB12 (user screenshots: lowering the collar opened a see-through gap at the neck -- there is no neck geometry under it)
# was 5.0           # NB10 (user: pads too high on the back -- lower them, show more neck): model units (~cm)
# SLIM was 0.15        # NB9 (user: modern, less bulky shoulder pads): upper torso / shoulders pulled in up to 15 %


def slim_shoulders(d, out, slim=SLIM):
    """Smooth, continuous squeeze of every vertex toward the centre line in the shoulder band: full at y >= 45,
    none below y 30; inside |x| <= 34 proportional to |x|, then a constant shift fading out by |x| 60 (arms move in
    with the shoulder, no seams since the same function moves coincident vertices identically)."""
    sc = apf_scene.parse_scene_system_part(d, outer_index=0, inner_index=0)
    n = [x for x in sc['nodes'] if x['meshes']][0]; m = n['meshes'][0]; s0 = m['streams'][0]
    C = np.array(m['position']['center']); S = np.array(m['position']['scale'])
    V = m['vertex_count']
    raw = np.frombuffer(d, '>i2', V * 4, s0['start']).reshape(-1, 4).astype(float)
    P = raw[:, :3] / 32767 * S + C
    ay = np.abs(P[:, 0])
    sy = np.clip((P[:, 1] - 30.0) / 15.0, 0, 1)
    sy = sy * sy * (3 - 2 * sy)
    g = np.where(ay <= 34, ay, np.where(ay <= 45, 34.0, 34.0 * np.clip((60 - ay) / 15.0, 0, 1)))
    dx = -np.sign(P[:, 0]) * slim * g * sy
    # NB10: lower the back / shoulder top: full drop at y 59 (jersey + collar top), ramping from 0 at y 46; above
    # 59 (the neck stub) it fades back to 0 by y 67 so the neck stays attached to the head and stretches down.
    # Back-weighted: full behind (z <= -4), half at the sides, none on the chest (z >= 4).
    y = P[:, 1]
    # NB13: full drop from y 55 up to the jersey top (59.3); above it the collar ring stretches back to its own
    # top rim (y 63), which does NOT move -- so the head's neck still meets the collar (no see-through gap) and the
    # back-of-neck skin stub (y 55.6..66.7) is stretched down with the jersey
    # NB14: the whole back incl. the back collar rim (y up to 63.5) drops; above that it fades out by y 65 so the
    # top ring of the back-of-neck skin stub (y 66-67, tucked inside the head's neck) stays put
    wy = np.where(y <= 63.5, np.clip((y - 40.0) / 15.0, 0, 1), np.clip((65.0 - y) / 1.5, 0, 1))
    wy = wy * wy * (3 - 2 * wy)
    wz = np.clip((8.0 - P[:, 2]) / 6.0, 0, 1)        # NB15: full for the back AND the shoulder tops (z <= 2) -- no swoop by the neck; front collar (z >= 8) stays
    dy = -DROP * wy * wz
    # NB11: shoulder caps (front and back): bump in |x| peaking 16..26, fading by |x| 8 and 34; top band y 48 -> 58
    ax = np.abs(P[:, 0])
    wx = np.clip(np.minimum((ax - 9.0) / 6.0, (38.0 - ax) / 8.0), 0, 1)   # NB12: flat from |x| 15 to 30 (whole cap moves, shape kept)
    wx = wx * wx * (3 - 2 * wx)
    ws = np.clip((y - 36.0) / 22.0, 0, 1)        # long ramp: layers under the jersey (sleeve tops) drop almost as much, no poke-through
    ws = ws * ws * (3 - 2 * ws)
    dy = dy - SHOULDER_DROP * wx * ws * (y <= 60.0)
    # NB14: neck stub (draw 3): its bottom ring goes down with the jersey and is widened / wrapped forward so the
    # skin covers the back and sides of the neck down to the lowered collar (top ring unchanged)
    # the back-of-neck skin stub, found by shape (hi: draw 3; lo: draw 5) -- NB15: lo draw 3 is the torso!
    stub = None
    for k_ in range(min(8, n['draw_record_count'])):
        w_ = struct.unpack_from('>12I', d, n['draw_record_offset'] + k_ * 0x30)
        Q_ = P[w_[5]:w_[5] + w_[6]]
        if w_[6] < 60 and Q_[:, 1].min() > 54 and Q_[:, 1].max() > 65 and Q_[:, 2].max() < 0:
            stub = np.arange(w_[5], w_[5] + w_[6]); break
    stub = stub if stub is not None else np.zeros(0, int)
    dz = np.zeros(len(P))
    for i in stub:
        if P[i, 1] < 60.0:
            dy[i] = -DROP
            dx[i] = P[i, 0] * 0.2                         # NB15: modest widening

        else:
            dx[i] = 0.0; dy[i] = 0.0
    moved = 0
    for i in np.nonzero((dx != 0) | (dy != 0) | (dz != 0))[0]:
        q = P[i].copy(); q[0] += dx[i]; q[1] += dy[i]; q[2] += dz[i]
        qq = np.clip(np.round((q - C) / S * 32767), -32767, 32767)
        struct.pack_into('>3h', out, s0['start'] + i * 8, int(qq[0]), int(qq[1]), int(qq[2])); moved += 1
    return moved


COLLAR_SKIN = False  # NB14 (user: neither A nor B) -- was True
#   # NB13: the stretched collar ring (draw 2) is drawn with the neck-skin material (draw 3's) -> more neck


def collar_to_skin(d, out):
    if not COLLAR_SKIN:
        return
    sc = apf_scene.parse_scene_system_part(d, outer_index=0, inner_index=0)
    n = [x for x in sc['nodes'] if x['meshes']][0]
    o2, o3 = n['draw_record_offset'] + 2 * 0x30, n['draw_record_offset'] + 3 * 0x30
    m2, m3 = struct.unpack_from('>I', d, o2 + 32)[0], struct.unpack_from('>I', d, o3 + 32)[0]
    assert (m2, m3) == (2, 3), (m2, m3)
    struct.pack_into('>I', out, o2 + 32, m3)


def build(index_0a: Path, widen=WIDEN):
    name = 'global.iff'
    e, rec, raw, blocks = B.read_source(index_0a, name)
    sw, info = {}, {}
    for scn in ('player', 'player_lo'):
        b, o, ln = B.part_location(rec, scn, 'SCNE', 0)
        src = blocks[b][o:o + ln]
        new, r = patch(src, widen, tall=TALL, anchor=TALL_C)
        new, r2 = patch(src, NAME_WIDEN, back=2, out=bytearray(new), tall=NAME_TALL, anchor=NAME_ANCHOR)
        import shoulder_reshape as SR                 # NB16: measured column remap (replaces slim_shoulders)
        new = bytearray(new); mv = SR.reshape(src, new)
        hb = SR.lower_head_bone(src, new)
        collar_to_skin(src, new)
        sw[(scn, 'SCNE', 0)] = bytes(new); info[scn] = (r, r2, mv, hb)
    pkg, rep = B.build_package(index_0a, name, sw)
    B.verify_package(pkg, index_0a, name, sw)
    rep['uv'] = info
    return pkg, rep


if __name__ == '__main__':
    pkg, r = build(Path(sys.argv[1]))
    Path(sys.argv[2]).write_bytes(pkg); print(len(pkg), r.get('changed_blocks'), r['uv'])
