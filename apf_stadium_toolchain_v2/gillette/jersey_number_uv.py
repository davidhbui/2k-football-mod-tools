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
import apf_pkg_build as B, apf_scene, apf_inner  # noqa

WIDEN = 1.45        # NB6 (user: a tiny bit too wide at 1.6)
NAME_WIDEN = 1.3    # NB22 (user: 1.4 too bold for the game font; 1.2 before)
# NB7 (user photo of MAYE 10): taller numbers (about the panel centre, using its spare v room -0.1..1.1) and a
# taller name growing upward from its baseline (the plate's v runs -0.51..1.22; text bottom stays at v 1)
TALL, TALL_C = 0.9, 0.5          # NB34: shrink about the middle (top-anchored put the digit tops at the panel edge)
_TALL_NB25 = 0.9, 0.0          # NB25 (user: numbers a bit too tall) -- 10 % shorter, top edge kept (was 1.0, 0.5)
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


NUM_DROP = 0.03     # NB34: digits a little lower on the panel (v units)
UNTAPER = True      # NB23 (user: numbers taper in at the top -- the slimmed chest squeezes the panel's upper part)


def untaper(d, out, slim):
    """The body slim moves x by -slim*|x|*sy(y) (sy: smoothstep 0 at y 30 .. 1 at y 45), so the number panel is
    narrower at the top and the digits taper.  Per vertex, scale u about the panel's centre-line u by the same
    factor f = 1 - slim*sy(y): the texture then keeps a constant width per cm on the jersey (no taper)."""
    sc = apf_scene.parse_scene_system_part(d, outer_index=0, inner_index=0)
    n = [x for x in sc['nodes'] if x['meshes']][0]; m = n['meshes'][0]
    s0, s1 = m['streams'][0], m['streams'][1]
    C = np.array(m['position']['center']); S = np.array(m['position']['scale'])
    w = struct.unpack_from('>12I', d, n['draw_record_offset'] + (n['draw_record_count'] - 1) * 0x30)
    vs = np.arange(w[5], w[5] + w[6])
    P = np.frombuffer(d, '>i2', m['vertex_count'] * 4, s0['start']).reshape(-1, 4)[vs, :3] / 32767 * S + C
    U = np.array([struct.unpack_from('>h', out, s1['start'] + v * 24 + 6)[0] / 16384.0 for v in vs])
    import shoulder_reshape as _SR
    sy = np.clip((P[:, 1] - _SR.SLIM_Y[0]) / (_SR.SLIM_Y[1] - _SR.SLIM_Y[0]), 0, 1); sy = sy * sy * (3 - 2 * sy)
    f = 1 - slim * sy
    rep = []
    for side in (P[:, 2] >= 0, P[:, 2] < 0):              # front and back panels: own centre line
        if side.sum() < 3:
            continue
        a, c = np.polyfit(P[side, 0], U[side], 1)        # u = a*x + c  ->  centre-line u = c
        Vv = np.array([struct.unpack_from('>h', out, s1['start'] + v * 24 + 14)[0] / 16384.0 for v in vs[side]])
        av, _ = np.polyfit(P[side, 1], Vv, 1)             # dv / dy on this panel
        Pn = np.frombuffer(bytes(out), '>i2', m['vertex_count'] * 4, s0['start']).reshape(-1, 4)[vs[side], :3] / 32767 * S + C
        for v, u, ff, vv, dy in zip(vs[side], U[side], f[side], Vv, Pn[:, 1] - P[side, 1]):
            struct.pack_into('>h', out, s1['start'] + v * 24 + 6, int(round((c + (u - c) * ff) * 16384)))
            # NB23: the pad remap lowered the panel's top part -- keep the digits at their stock height and size
            struct.pack_into('>h', out, s1['start'] + v * 24 + 14, int(round((vv - NUM_DROP) * 16384)))   # NB34: digits ride down with the lowered panel top (the dy compensation pushed their tops out of the panel -> cut off)
        rep.append(round(float(c), 3))
    return rep


HELMET_F7_OCC = '/tmp/gs/like/f7feat.npz'   # NB45: F7 vents / panel grooves darkened in the shared occlusion map
ARM_TUCK = True   # NB52
import facemask_swap as _FSB
FM_SWAPS = _FSB.BATCH1   # FM1
PAD_GROUPS_BM1 = {'hires': {'l_Upper_Shoulder_Pad': 10, 'r_Upper_Shoulder_Pad': 16},
              'lores': {'def_L_Lo_Pad': 10, 'def_R_Lo_Pad': 10}}   # BM1 test (stock: 9 / 15)
PAD_GROUPS = PAD_GROUPS_BM1   # GS158: kept (user)
SCOREBUG_ESPN = False         # SB1 off for now (GS162, user 2026-10-26: freeze on defensive play select, cause unknown)
CARD_FOLLOW = True   # NB53
HELMET_OCC_CLEAN = 0   # SF1: stock shape again -> stock baked facemask shadows line up
_HELMET_OCC_CLEAN_F7 = 240   # NB50
HELMET_PADS_BLACK = 22   # NB54
HELMET_STYLE = 'sf'   # SF1 (2026-10-24): switched from the F7 ('fit', see Helmet-F7-Attempts.md)
_HELMET_STYLE_F7 = 'fit'   # NB46: silhouette fitted to the F7 Pro profile photo   # NB42: Schutt F7-style shell warp (includes the 4 % size-up)
HELMET_SCALE = 1.04   # NB33 (user: 1.07 a tiny bit too big)
_HELMET_SCALE_NB30 = 1.07   # NB30 (user: helmets a bit small) -- whole helmet_00 scene scaled about the head centre


def helmet_scaled(src: bytes, k=None):
    import helmet_warp as HW
    k = HELMET_SCALE if k is None else k
    HW.warp.__defaults__ = (dict(scale=k, stretch_z=1.0, crown_rise=0.0, rear_flare=0.0, rear_drop=0.0, bumper=0.0, jaw_down=0.0, jaw_fwd=0.0, ridge=0.0),)   # warp's default arg is bound at def time
    new, rep, allowed = HW.apply(src)
    assert HW.verify(src, new, allowed)[1] == 0
    return new, rep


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
        new = bytearray(new); mv = SR.reshape_level(src, new)
        hb = SR.lower_head_bone(src, new)
        # SR.pad_reskin(src, new)                     # NB38: off -- rigid caps stuck out more (GS113); stock weights again
        import arm_tape as AT                          # NB31: turf tape run up and down the arm
        # AT.apply(src, new)                          # NB32: off (user: rough -- the stretched patch does not follow the arm)
        if UNTAPER:
            hb = (hb, untaper(src, new, SR.RESHAPE_SLIM))
        collar_to_skin(src, new)
        if ARM_TUCK:
            import arm_tuck as _AT
            info[scn + '_tuck'] = _AT.apply_n(src, new)   # NB53: arm skin kept inside the sleeve
        if CARD_FOLLOW:
            import card_follow as _CF
            info[scn + '_cards'] = _CF.apply(src, new)   # NB53: hidden shoulder cards follow the slimmer sleeve
        sw[(scn, 'SCNE', 0)] = bytes(new); info[scn] = (r, r2, mv, hb)
    if HELMET_SCALE != 1.0:
        b, o_, ln = B.part_location(rec, 'helmet_00', 'SCNE', 0)
        hsrc = blocks[b][o_:o_ + ln]
        if HELMET_STYLE == 'fit':
            import helmet_fit as HFt, helmet_warp as HW
            hnew, hrep, allowed = HFt.apply(hsrc); assert HW.verify(hsrc, hnew, allowed)[1] == 0
        elif HELMET_STYLE == 'sf':                     # SF1: Riddell SpeedFlex
            import helmet_sf as HSF, helmet_warp as HW
            hnew, hrep, allowed = HSF.apply(hsrc); assert HW.verify(hsrc, hnew, allowed)[1] == 0
        elif HELMET_STYLE == 'f7':
            import helmet_f7 as H7, helmet_warp as HW
            hnew, hrep, allowed = H7.apply(hsrc); assert HW.verify(hsrc, hnew, allowed)[1] == 0
        else:
            hnew, hrep = helmet_scaled(hsrc)
        if FM_SWAPS:                                   # FM1: Madden facemasks into cage slots (in place)
            import facemask_swap as _FS, helmet_sf as _HSF
            hnew, info['facemasks'] = _FS.apply(hnew, FM_SWAPS, _HSF.SCALE)
            import uniform_numbers as _U2
            from build_xbox_gallery import decode_base as _db2
            for _sl, _nm in FM_SWAPS.items():
                if not isinstance(info['facemasks'].get(_sl), tuple) or info['facemasks'][_sl][1] == 'does not fit': continue
                _r = _FS.pick_lod(_nm, 10 ** 6, 10 ** 7, _HSF.SCALE)
                _f = [x for x in rec.files if x.name == f'cage_{_sl:02d}'][0]
                _md = apf_inner.parse_txtr_metadata(blocks[_f.parts[0].block_index][_f.parts[0].offset:_f.parts[0].offset + _f.parts[0].length])
                _bo = blocks[_f.parts[-1].block_index][_f.parts[-1].offset:_f.parts[-1].offset + _f.parts[-1].length]
                _d = _U2.XD._encode_all_levels(f'cage_{_sl:02d}', _bo, _md, _FS.icon(_r[1], _r[2]), mode='box')[0]
                assert len(_d) == len(_bo)
                sw[(f'cage_{_sl:02d}', 'TXTR', len(_f.parts) - 1)] = _d
        sw[('helmet_00', 'SCNE', 0)] = hnew
        if HELMET_F7_OCC:
            import numpy as _np
            import uniform_numbers as _U
            from PIL import Image as _I
            from build_xbox_gallery import decode_base as _db
            fo = [x for x in rec.files if x.name == 'helmet_00_occlusion'][0]
            mdo = apf_inner.parse_txtr_metadata(blocks[fo.parts[0].block_index][fo.parts[0].offset:fo.parts[0].offset + fo.parts[0].length])
            bo = blocks[fo.parts[-1].block_index][fo.parts[-1].offset:fo.parts[-1].offset + fo.parts[-1].length]
            w_, h_, rgba_ = _db(apf_inner, mdo, bo)
            a_ = _np.asarray(_I.frombytes('RGBA', (w_, h_), rgba_)).astype(_np.float32)
            O_ = _np.load(HELMET_F7_OCC)['O']
            import cv2 as _cv
            O_ = _cv.resize(O_.astype(_np.float32), (w_, h_))
            if HELMET_OCC_CLEAN:      # NB50: stock baked facemask shadows on the outer shell no longer line up -> lift them
                zf = _np.load(HELMET_F7_OCC); okm = zf['ok']
                if 'out' in zf.files: okm = okm & zf['out']
                import scipy.ndimage as _nd
                okm = _nd.binary_dilation(okm, iterations=3)
                okm = _cv.resize(okm.astype(_np.uint8), (w_, h_), interpolation=_cv.INTER_NEAREST) > 0
                for ch in (0, 1):
                    a_[..., ch] = _np.where(okm, _np.maximum(a_[..., ch], HELMET_OCC_CLEAN), a_[..., ch])
            a_[..., :3] *= O_[..., None]
            if HELMET_PADS_BLACK:     # NB54: interior / cheek pads black like the F7
                zf = _np.load(HELMET_F7_OCC)
                if 'pads' in zf.files:
                    pm = _cv.resize(zf['pads'].astype(_np.uint8), (w_, h_), interpolation=_cv.INTER_NEAREST) > 0
                    for ch in (0, 1):
                        a_[..., ch] = _np.where(pm, HELMET_PADS_BLACK, a_[..., ch])
            od = _U.XD._encode_all_levels('helmet_00_occlusion', bo, mdo, _I.fromarray(a_.clip(0, 255).astype(_np.uint8), 'RGBA'), mode='box')[0]
            assert len(od) == len(bo)
            sw[('helmet_00_occlusion', 'TXTR', len(fo.parts) - 1)] = od; info['helmet_00'] = (HELMET_SCALE, round(hrep['helmet_hi']['max_move_cm'], 2))
    if PAD_GROUPS:                                     # BM1: shoulder-pad bones follow the upper-arm scale group
        import zlib as _z
        for bsm, moves in PAD_GROUPS.items():
            b_, o2, ln2 = B.part_location(rec, bsm, 'BoneScaleMap', 0)
            d_ = bytearray(blocks[b_][o2:o2 + ln2]); nb_ = struct.unpack_from('>I', d_, 4)[0]
            hs_ = struct.unpack_from(f'>{nb_}I', d_, 28)
            for bone, g in moves.items():
                i_ = hs_.index(_z.crc32(bone.encode()) & 0xffffffff)
                struct.pack_into('>I', d_, 28 + 4 * nb_ + 4 * i_, g)
            sw[(bsm, 'BoneScaleMap', 0)] = bytes(d_)
    if SCOREBUG_ESPN:
        sys.path.insert(0, str(Path(__file__).resolve().parent / 'scorebug'))
        import sb_espn as _SB
        _s, info['scorebug'] = _SB.swaps(rec, blocks)
        sw.update(_s)
    pkg, rep = B.build_package(index_0a, name, sw)
    B.verify_package(pkg, index_0a, name, sw)
    rep['uv'] = info
    return pkg, rep


if __name__ == '__main__':
    pkg, r = build(Path(sys.argv[1]))
    Path(sys.argv[2]).write_bytes(pkg); print(len(pkg), r.get('changed_blocks'), r['uv'])
