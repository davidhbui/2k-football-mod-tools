#!/usr/bin/env python3
"""GS: Gillette written into Federal Financial Stadium's own buffers (same-topology writer, README section 3).

Changes to the donor stadium SCNE (part length unchanged; no node / draw record / buffer moves):
  * vertex bytes inside each filled draw's vertex window, index values inside its index slice;
  * unused windows of fillable draws collapse to one hide point under the field;
  * animated / skinned nodes: every index -> the draw's first vertex (HIDE_INDEX_NODES);
  * material tints (0x00011d02 floats) of the materials we fill;
  * bounding spheres of the nodes we touch.
Kept untouched: lights, glow sprites, screens + live digits, effects (federals_donor.KEEP).

    python3 gillette_inplace.py --tag gs1
"""
from __future__ import annotations

import argparse
import hashlib
import json
import os
import struct
import sys
from pathlib import Path

import numpy as np
from PIL import Image

HERE = Path(__file__).resolve().parent
TC = HERE.parent / 'tc' / 'apf_stadium_toolchain'
sys.path[:0] = [str(HERE), str(TC / 'tools'), str(TC), str(HERE.parent / 'sfgame')]
import apf_scene                                                     # noqa: E402
from apf_scne_mesh_writer import NewMesh, encode_vertices, bounding_sphere, RESTART   # noqa: E402
from strip2 import triangles_to_strip_ends as to_strip               # noqa: E402
import extmat                                                        # noqa: E402
import tex_patch                                                     # noqa: E402
import apf_inner                                                     # noqa: E402
import federals_donor as MD                                          # noqa: E402
import gillette_model as GM                                          # noqa: E402
import gillette_glows as GG                                          # noqa: E402
import gillette_crowd as GC                                          # noqa: E402

HIDE = struct.pack('>3f', 0.0, -5000.0, 0.0)
u32 = lambda d, o: struct.unpack_from('>I', d, o)[0]


def srgb_lin(h):
    c = np.array([int(h[i:i + 2], 16) for i in (1, 3, 5)]) / 255.0
    return np.where(c <= 0.04045, c / 12.92, ((c + 0.055) / 1.055) ** 2.4)


def material_tint_offset(d, mat):
    mc = u32(d, 0x30); mp = 0x38 + u32(d, 0x38) - 1
    s = mp + mat * 0x28 + 0x20 + u32(d, mp + mat * 0x28 + 0x20) - 1
    e = mp + (mat + 1) * 0x28 + 0x20 + u32(d, mp + (mat + 1) * 0x28 + 0x20) - 1 if mat + 1 < mc else s + 0x300
    hits = [o + 4 for o in range(s, e - 19, 4) if u32(d, o) == 0x00011d02]
    assert len(hits) == 1, (mat, hits)
    return hits[0]


def flat_texel(img):
    """(u, v, rgb): centre of the flattest opaque mid-bright block of the texture."""
    im = np.asarray(img.convert('RGBA')).astype(float)
    H, W = im.shape[:2]
    b = max(4, min(W, H) // 8)
    best = None
    for y in range(0, H - b + 1, max(1, b // 2)):
        for x in range(0, W - b + 1, max(1, b // 2)):
            blk = im[y:y + b, x:x + b]
            if blk[..., 3].min() < 250:
                continue
            lum = blk[..., :3].mean(2)
            sat = (blk[..., :3].max(2) - blk[..., :3].min(2)).mean()
            score = lum.std() * 2 + sat * 0.5 + abs(lum.mean() - 150) * 0.15
            if best is None or score < best[0]:
                best = (score, x, y, blk[..., :3].reshape(-1, 3).mean(0))
    if best is None:
        raise SystemExit('no opaque block in a texture we fill: pick another material')
    _, x, y, rgb = best
    return (x + b / 2) / W, (y + b / 2) / H, rgb


def material_setup(d0, d1):
    mt = extmat.mat_tex(d0)
    out = {}
    for g, keys, mats in MD.GROUPS:
        if g in getattr(MD, 'ART_GROUPS', ()):
            continue                                   # GS5: textured art keeps the donor tint (1.0) and model UVs
        for m in mats:
            t = sorted(mt[m], key=lambda x: x[1])[0][0]           # diffuse = first texture ref in the payload
            if g == 'glass' and t == getattr(MD, 'GLASS_TEX', None):     # GS31: our window pattern, mean texel
                import gillette_art as GA_
                mv = float(np.asarray(GA_.glass_pattern()).mean())
                u, v, rgb = 0.5, 0.5, np.array([mv, mv, mv])
            else:
                u, v, rgb = flat_texel(tex_patch.decode(d1, d0, t))
            if g in MD.SEAT_TINT:                      # seats: the model's per-seat UVs on the cushion texture
                tint = np.array(MD.SEAT_TINT[g]) * 151.0 / max(rgb.mean(), 1.0)
            else:
                col = srgb_lin(MD.HEX[g]) * MD.GAIN_OVERRIDE.get(g, MD.K_GAIN)
                tint = col * 150.0 / np.maximum(rgb, 20.0)
            out[m] = {'uv': (u, v), 'tint': (*map(float, tint), 1.0), 'group': g, 'tex': t,
                      'texel_rgb': [round(float(c)) for c in rgb]}
    return out


def tangents(P, N, UV, T):
    tan = np.zeros((len(P), 3))
    for a, b, c in T:
        e1, e2 = P[b] - P[a], P[c] - P[a]
        d1, d2 = UV[b] - UV[a], UV[c] - UV[a]
        r = d1[0] * d2[1] - d2[0] * d1[1]
        t = (e1 * d2[1] - e2 * d1[1]) / r if abs(r) > 1e-12 else e1
        tan[[a, b, c]] += t
    tan -= N * (tan * N).sum(1, keepdims=True)
    L = np.linalg.norm(tan, axis=1, keepdims=True)
    fallback = np.cross(N, [0, 1, 0]); fallback[np.linalg.norm(fallback, axis=1) < 1e-6] = [1, 0, 0]
    tan = np.where(L > 1e-9, tan / np.maximum(L, 1e-9), fallback / np.linalg.norm(fallback, axis=1, keepdims=True))
    return np.hstack([tan, np.ones((len(P), 1))])


def weld(P, N, UV, T):
    key = np.round(np.hstack([P * 100, N * 50, UV * 1000])).astype(np.int64)
    _, first, inv = np.unique(key, axis=0, return_index=True, return_inverse=True)
    return P[first], N[first], UV[first], inv.reshape(-1)[T]


def is_keep(name):
    return name in MD.KEEP or name.startswith(MD.KEEP_PREFIX)


def slots_of(orig, sc):
    slots = []
    for n in sc['nodes']:
        if not n['meshes'] or is_keep(n['name']) or n['name'] in MD.HIDE_INDEX_NODES:
            continue
        if (n['hierarchy'] or {}).get('count', 1) != 1:
            continue
        for k in range(n['draw_record_count']):
            w = struct.unpack_from('>12I', orig, n['draw_record_offset'] + k * 0x30)
            slots.append({'node': n['index'], 'name': n['name'], 'k': k, 'first': w[1], 'count': w[2],
                          'minv': w[5], 'range': w[6], 'mat': w[8], 'used': 0})
    return slots


def fill_scene(orig, sc, parts, mats, lmrec=None):
    buf = bytearray(orig)
    node_by = {n['index']: n for n in sc['nodes']}
    slots = slots_of(orig, sc)
    report, touched, allowed = [], set(), []

    def pos_off(n):
        return [d for d in n['vertex_declarations'] if d['indexed_semantic'] == 'POSITION0'][0]['byte_offset']

    def hide_window(s, start):
        n = node_by[s['node']]; st = n['meshes'][0]['streams'][0]
        po = pos_off(n)
        for v in range(s['minv'] + start, s['minv'] + s['range']):
            o = st['start'] + v * st['stride']
            buf[o + po:o + po + 12] = HIDE
        a = st['start'] + s['minv'] * st['stride']
        allowed.append((a, a + s['range'] * st['stride']))
        touched.add(s['node'])

    for gname, keys, gmats in MD.GROUPS:
        Ps, Ns, UVs, tl, base = [], [], [], [], 0
        for k in keys:
            P, N, UV, T = parts[k].arrays()
            if not len(T):
                continue
            P, N, UV, T = weld(P * 100.0, N, UV, T)          # model metres -> game centimetres
            Ps.append(P); Ns.append(N); UVs.append(UV)
            tl += [tuple(int(x) + base for x in t) for t in T]
            base += len(P)
        if not tl:
            continue
        P = np.vstack(Ps); N = np.vstack(Ns); UV = np.vstack(UVs)
        if gname == 'glass' and getattr(MD, 'GLASS_TEX', None) is not None:   # GS31: world-space window UVs
            import gillette_art as GA_
            hz = N.copy(); hz[:, 1] = 0
            ln = np.linalg.norm(hz, axis=1, keepdims=True)
            hz = np.where(ln > 0.3, hz / np.maximum(ln, 1e-9), np.array([0.0, 0.0, 1.0]))
            tdir = np.stack([-hz[:, 2], np.zeros(len(hz)), hz[:, 0]], 1)
            UV = np.stack([(P * tdir).sum(1) / (GA_.GLASS_TILE[0] * 100.0), -P[:, 1] / (GA_.GLASS_TILE[1] * 100.0)], 1)
        TAN = tangents(P, N, UV, np.array(tl))
        # README rule 9: anything that can show through a seat cut-out is drawn before the seat nodes, so every
        # non-seat group prefers draws in nodes before the first seat node
        late = (lambda s: 0) if gname in MD.SEAT_TINT else (lambda s: int(s['node'] >= MD.FIRST_SEAT_NODE))
        cand = sorted([s for s in slots if s['mat'] in gmats and not s['used']],
                      key=lambda s: (late(s), gmats.index(s['mat']), -s['range']))
        cur = 0
        for s in cand:
            if cur >= len(tl):
                break
            verts, j = set(), cur
            while j < len(tl):
                new = set(tl[j]) - verts
                if len(verts) + len(new) > s['range']:
                    break
                verts |= new; j += 1

            def fit(jj):
                vid_ = sorted({v for t in tl[cur:jj] for v in t})
                remap = {v: i for i, v in enumerate(vid_)}
                return vid_, to_strip(np.array([[remap[v] for v in t] for t in tl[cur:jj]]))
            vid, strip = fit(j)
            if len(strip) > s['count']:
                lo, hi, best = cur, j, None
                while hi - lo > 1:
                    mid = (lo + hi) // 2
                    v_, s_ = fit(mid)
                    if len(s_) <= s['count']:
                        lo, best = mid, (v_, s_)
                    else:
                        hi = mid
                j = lo
                if best is not None:
                    vid, strip = best
            if j == cur:
                continue
            n = node_by[s['node']]; st = n['meshes'][0]['streams'][0]
            vid = np.array(vid)
            if gname in MD.SEAT_TINT or gname in getattr(MD, 'ART_GROUPS', ()) or \
                    (gname == 'glass' and getattr(MD, 'GLASS_TEX', None) is not None):
                uv0 = UV[vid]                                      # per-seat UVs (back + pan per 50 cm)
            else:
                uv0 = np.tile(mats[s['mat']]['uv'], (len(vid), 1))  # one flat texel of this draw's own texture
            lm = np.tile(MD.LIT_UV, (len(vid), 1))
            mesh = NewMesh(positions=P[vid], normals=N[vid], uv0=uv0, uv1=lm, tangents=TAN[vid], groups=[])
            raw = encode_vertices(n['vertex_declarations'], st['stride'], mesh)
            o = st['start'] + s['minv'] * st['stride']
            if lmrec is not None:                      # GS9: per-time-of-day lightmap texels are written later
                tc = [d for d in n['vertex_declarations'] if d['indexed_semantic'] == 'TEXCOORD0'][0]
                assert tc['format_name'] == 'float16x4', (s['name'], tc['format_name'])
                lmrec.append((o, st['stride'], tc['byte_offset'], P[vid].copy(), N[vid].copy(), gname))
            buf[o:o + len(raw)] = raw
            hide_window(s, len(vid))
            idx = [RESTART if i == RESTART else i + s['minv'] for i in strip]
            idx += [idx[-1]] * (s['count'] - len(idx))
            io = n['index_offset'] + s['first'] * 2
            struct.pack_into(f'>{len(idx)}H', buf, io, *idx)
            allowed.append((io, io + 2 * s['count']))
            s['used'] = len(vid)
            report.append({'group': gname, 'node': s['name'], 'draw': s['k'], 'material': s['mat'],
                           'vertices': int(len(vid)), 'window': s['range'], 'indices': len(strip), 'slice': s['count']})
            cur = j
        if cur < len(tl):
            left = len({v for t in tl[cur:] for v in t})
            raise SystemExit(f'{gname}: {len(tl) - cur} triangles ({left} vertices) did not fit the available draws')
    hidden_slots = 0
    for s in slots:
        if not s['used']:
            hide_window(s, 0)
            hidden_slots += 1
    report.append({'group': 'hidden_windows', 'draws': hidden_slots})
    return buf, report, touched, node_by, allowed


def hide_by_indices(buf, sc, allowed):
    done = []
    per_draw = getattr(MD, 'HIDE_DRAW_MATS', {})
    for n in sc['nodes']:
        if n['name'] not in MD.HIDE_INDEX_NODES and n['name'] not in per_draw:
            continue
        for k in range(n['draw_record_count']):
            w = struct.unpack_from('>12I', buf, n['draw_record_offset'] + k * 0x30)
            if n['name'] in per_draw and w[8] not in per_draw[n['name']]:
                continue
            first, count, minv = w[1], w[2], w[5]
            o = n['index_offset'] + 2 * first
            for j in range(count):
                if struct.unpack_from('>H', buf, o + 2 * j)[0] != RESTART:
                    struct.pack_into('>H', buf, o + 2 * j, minv)
            allowed.append((o, o + 2 * count))
        done.append(n['name'])
    return done


def _unpack1010(u):
    v = [(u >> s) & 0x3FF for s in (0, 10, 20)]
    return np.array([(x - 1024 if x >= 512 else x) / 511.0 for x in v])


def _pack1010(v, top):
    q = [int(round(max(-1.0, min(1.0, c)) * 511)) & 0x3FF for c in v]
    return q[0] | (q[1] << 10) | (q[2] << 20) | (top & 0xC0000000)


def move_boards(buf, sc, allowed, touched):
    """GS4b: rigid move (rotation + uniform scale + translation) of Federals' scoreboards onto GM.CLUB_BOARDS."""
    done = []
    for name, key in getattr(MD, 'BOARD_MOVES', {}).items():
        n = [x for x in sc['nodes'] if x['name'] == name][0]
        st = n['meshes'][0]['streams'][0]; S = st['stride']; V = n['meshes'][0]['vertex_count']
        dc = {d['indexed_semantic']: d for d in n['vertex_declarations']}
        assert dc['POSITION0']['format_name'] == 'float32x3' and dc['NORMAL0']['format_name'] == 'snorm10_10_10'
        po, no = dc['POSITION0']['byte_offset'], dc['NORMAL0']['byte_offset']
        to_ = dc['TANGENT0']['byte_offset'] if 'TANGENT0' in dc else None
        P = np.array([struct.unpack_from('>3f', buf, st['start'] + v * S + po) for v in range(V)])
        face = []
        for k in range(n['draw_record_count']):
            w = struct.unpack_from('>12I', buf, n['draw_record_offset'] + k * 0x30)
            if w[8] == MD.BOARD_FACE_MAT:
                face += list(range(w[5], w[5] + w[6]))
        F = P[face]; c = F.mean(0)
        _, _, vt = np.linalg.svd(F - c)
        nd = vt[2]
        navg = np.mean([_unpack1010(struct.unpack_from('>I', buf, st['start'] + v * S + no)[0]) for v in face], axis=0)
        if nd @ navg < 0:
            nd = -nd
        nd[1] = 0; nd /= np.linalg.norm(nd)
        up = np.array([0, 1.0, 0])
        rd = np.cross(up, nd)
        width = np.ptp(F @ rd)
        tgt = GM.CLUB_BOARDS[key]
        nt = np.array(tgt['normal'], float); rt = np.cross(up, nt)
        R = np.stack([rt, up, nt], 1) @ np.stack([rd, up, nd], 1).T
        s = tgt['width'] * 100.0 / width
        T = np.array(tgt['centre'], float) * 100.0
        for v in range(V):
            o = st['start'] + v * S
            p2 = T + s * (R @ (P[v] - c))
            struct.pack_into('>3f', buf, o + po, *p2)
            u = struct.unpack_from('>I', buf, o + no)[0]
            struct.pack_into('>I', buf, o + no, _pack1010(R @ _unpack1010(u), u))
            if to_ is not None:
                tq = np.array(struct.unpack_from('>4h', buf, o + to_), float)
                t2 = R @ (tq[:3] / 32767.0)
                struct.pack_into('>3h', buf, o + to_, *[int(round(max(-1, min(1, x)) * 32767)) for x in t2])
        allowed.append((st['start'], st['start'] + V * S))
        touched.add(n['index'])
        done.append((name, key, round(float(s), 4), [round(float(x)) for x in T]))
    return done


def finish(buf, node_by, touched, mats, allowed):
    for m, info in mats.items():
        o = material_tint_offset(bytes(buf), m)
        struct.pack_into('>4f', buf, o, *info['tint'])
        allowed.append((o, o + 16))
    for i in touched:
        n = node_by[i]; st = n['meshes'][0]['streams'][0]
        po = [d for d in n['vertex_declarations'] if d['indexed_semantic'] == 'POSITION0'][0]['byte_offset']
        V = n['meshes'][0]['vertex_count']
        pts = np.array([struct.unpack_from('>3f', buf, st['start'] + v * st['stride'] + po) for v in range(V)])
        live = pts[:, 1] > -4000
        pts = pts[live] if live.any() else pts
        c, r = bounding_sphere(pts)
        f = n['offset']
        struct.pack_into('>f', buf, f + 0x10, float(r))
        for k in range(3):
            struct.pack_into('>f', buf, f + 0x30 + 4 * k, float(c[k]))
        allowed += [(f + 0x10, f + 0x14), (f + 0x30, f + 0x3C)]


def _marker_translation(raw, shape_name):
    name = shape_name.encode('utf-16-be') + b'\0\0'
    so = raw.find(name)
    assert so >= 0, shape_name
    a = np.frombuffer(raw[:len(raw) // 4 * 4], '>u4').astype(np.int64)
    hit = np.where(np.arange(len(a), dtype=np.int64) * 4 + a - 1 == so)[0]
    assert len(hit) == 1, (shape_name, hit)
    p = int(hit[0]) * 4
    t, c = p - 0x10, p + 0x20
    tv, cv = struct.unpack_from('>4f', raw, t), struct.unpack_from('>4f', raw, c)
    assert tv[3] == 1.0 and cv[3] == 0.0 and tv[:3] == cv[:3], (shape_name, tv, cv)
    return t, c


def _jumbotron_section(raw, k):
    tag = ''.join(ch + '_' for ch in f'jumbotron{k}')[:-1]
    i = raw.find(tag.encode('utf-16-be'))
    assert i >= 0, tag
    mk = 'STADIUMPREPAREJUMBOTRONS_MARKER'.encode('utf-16-be')
    j = raw.find(mk, i)
    assert 0 <= j - i < 0x60, 'jumbotron marker'
    o = (j + len(mk) + 2 + 15) // 16 * 16
    pos = o + 16
    assert struct.unpack_from('>f', raw, pos + 12)[0] == 0.0
    return pos


def hide_emitters(buf, sc, allowed):
    """Steam emitters: hierarchy vector_a / vector_b y -> 1 km under the field (Cleveland WM79)."""
    done = []
    for n in sc['nodes']:
        if n['name'] in getattr(MD, 'STEAM_EMITTERS', ()):
            o = n['hierarchy']['records'][0]['offset']
            for k in (0, 16):
                struct.pack_into('>f', buf, o + k + 4, MD.STEAM_HIDE_Y)
                allowed.append((o + k + 4, o + k + 8))
            done.append(n['name'])
    return done


def move_jumbotrons(buf, allowed):
    """Screens: marker transform + section position, size (5th record) and facing (forward / UP / RIGHT records +
    the marker's rotation rows) -- GS4.  Section records: value then (2, label hash): POSITION, forward, UP, RIGHT,
    size (w, h, 1)."""
    moved = []
    raw = bytes(buf)
    for k, shape, key in MD.JUMBO:
        t, c = _marker_translation(raw, shape)
        so = _jumbotron_section(raw, k)
        target = np.array(MD.JUMBO_HIDE if key == 'hide' else np.array(GM.SCREENS[key], float) * 100.0)
        struct.pack_into('>4f', buf, t, *target, 1.0)
        struct.pack_into('>4f', buf, c, *target, 0.0)
        struct.pack_into('>3f', buf, so, *target)
        allowed += [(t, t + 16), (c, c + 16), (so, so + 12)]
        labels = [struct.unpack_from('>II', raw, so + 0x10 + 0x20 * i) for i in range(5)]
        assert [h for _, h in labels] == [0x801f78b9, 0xa7cff784, 0xed7eea1a, 0x439eb7a4, 0x1b12e734], labels
        w, h, one = struct.unpack_from('>3f', raw, so + 0x80)
        assert one == 1.0
        if k in getattr(MD, 'JUMBO_SIZE', {}):
            w, h = MD.JUMBO_SIZE[k]
        sx, sy = getattr(MD, 'JUMBO_SIZE_SCALE', {}).get(k, (1.0, 1.0))
        w, h = w * sx, h * sy
        struct.pack_into('>2f', buf, so + 0x80, w, h)
        allowed.append((so + 0x80, so + 0x88))
        face = getattr(MD, 'JUMBO_FACING', {}).get(key)
        if face:
            fwd, right = (np.array(v, float) for v in face)
            struct.pack_into('>3f', buf, so + 0x20, *fwd)
            struct.pack_into('>3f', buf, so + 0x40, 0.0, 1.0, 0.0)
            struct.pack_into('>3f', buf, so + 0x60, *right)
            allowed += [(so + 0x20, so + 0x2C), (so + 0x40, so + 0x4C), (so + 0x60, so + 0x6C)]
            # marker rotation rows: right, up, forward (rows at -0x30 / -0x20 / -0x10 from the translation)
            struct.pack_into('>3f', buf, t - 0x30, *right)
            struct.pack_into('>3f', buf, t - 0x20, 0.0, 1.0, 0.0)
            struct.pack_into('>3f', buf, t - 0x10, *fwd)
            allowed += [(t - 0x30, t - 0x24), (t - 0x20, t - 0x14), (t - 0x10, t - 0x04)]
        moved.append((k, shape, key, [round(v) for v in target], [round(w, 1), round(h, 1)]))
    return moved


def verify(orig, new, allowed):
    a = np.frombuffer(orig, np.uint8); b = np.frombuffer(new, np.uint8)
    diff = np.nonzero(a != b)[0]
    mask = np.zeros(len(a), bool)
    for lo, hi in allowed:
        mask[lo:hi] = True
    outside = diff[~mask[diff]]
    return int(len(diff)), int(len(outside)), outside[:20].tolist()


def empty_crowd(raw):
    """Crowd with no spectators: header seat count 0, every section's seat count 0, seat table zeroed."""
    n_seats, n_sec, nine, ptr = struct.unpack_from('>4I', raw, 0)
    base = 0x0C + ptr - 1
    out = bytearray(raw)
    struct.pack_into('>I', out, 0, 0)
    for i in range(n_sec):
        o = 0x10 + i * 0x70 + 80
        struct.pack_into('>I', out, o + 4, 0)       # first
        struct.pack_into('>I', out, o + 8, 0)       # count
    out[base:base + n_seats * 32] = bytes(n_seats * 32)
    return bytes(out)


def night_radiance(raw):
    """Paint a small lit patch at LIT_TEXEL into the night stadium_radiance (2048x1024, 8888, A R G B in memory)."""
    import apf_inner
    out = bytearray(raw)
    cx, cy, r, rgb = MD.NIGHT_PATCH
    for y in range(cy - r, cy + r):
        for x in range(cx - r, cx + r):
            o = apf_inner._tiled_2d_offset(x, y, 2048, 2)
            out[o:o + 4] = bytes((0,) + tuple(rgb))
    return bytes(out)


def texture_block(d0, d1):
    """GS5: the art atlases over their free slots, flat normal maps and uniform 8-bit maps for the statue shader."""
    import gillette_art as GA
    import tex_patch8
    from ground_aovis_make import bc4_block
    blk = bytes(d1)
    for t, img in GA.atlases().items():
        blk, _ = tex_patch.write_texture(blk, d0, t, img)
    blk = bytearray(blk)
    for t in getattr(MD, 'FLAT_NORMAL', []):
        meta, b_at, m_at = tex_patch.texture_slot(d0, t)
        assert int(meta['format']) == 49
        flat = apf_inner._endian_swap(bc4_block(np.full(16, 128.0)) * 2, int(meta['endianness']))
        for at_, n_ in ((b_at, int(meta['vc_base_data_length'])), (m_at, int(meta['vc_mip_data_length']))):
            blk[at_:at_ + n_] = flat * (n_ // 16)
    blk = bytes(blk)
    if getattr(MD, 'GLASS_TEX', None) is not None:                 # GS31: window pattern
        import gillette_art as GA_
        blk, _ = tex_patch8.write_texture8(blk, d0, MD.GLASS_TEX, GA_.glass_pattern())
    for t, val in getattr(MD, 'FLAT_8BIT', {}).items():
        meta, _, _ = tex_patch.texture_slot(d0, t)
        blk, _ = tex_patch8.write_texture8(blk, d0, t, Image.new('L', (int(meta['width']), int(meta['height'])), val))
    assert len(blk) == len(d1)
    return blk


def apply_lightmap(buf, lmrec, tod):
    """GS9: TEXCOORD0.zw (float16) of every filled vertex -> its own gillette_shade patch texel for `tod`."""
    import gillette_shade as SH
    for o, stride, tco, P, N, gname in lmrec:
        uv = SH.lm_uv(P, N, tod, group=gname).astype('>f2')
        for i in range(len(P)):
            a = o + i * stride + tco + 4
            buf[a:a + 4] = uv[i].tobytes()


def build(tag, out_dir):
    out_dir = Path(out_dir); out_dir.mkdir(parents=True, exist_ok=True)
    orig = MD.SOURCE.read_bytes(); d1 = MD.BLOCK1.read_bytes()
    sc = apf_scene.parse_scene_system_part(orig, outer_index=0, inner_index=0)
    parts = GM.build()
    mats = material_setup(orig, d1)
    lmrec = [] if getattr(MD, 'SHADE', False) else None
    buf, report, touched, node_by, allowed = fill_scene(orig, sc, parts, mats, lmrec)
    hidden = hide_by_indices(buf, sc, allowed)
    glows = GG.place(buf, sc, GM.LAMP_ROWS, allowed, touched) if GM.LAMP_ROWS else None
    boards = move_boards(buf, sc, allowed, touched)
    finish(buf, node_by, touched, mats, allowed)
    jm = move_jumbotrons(buf, allowed)
    steam = hide_emitters(buf, sc, allowed)
    new = bytes(buf)
    assert len(new) == len(orig)
    sc2 = apf_scene.parse_scene_system_part(new, outer_index=0, inner_index=0)
    assert len(sc2['nodes']) == len(sc['nodes'])
    nd, no, sample = verify(orig, new, allowed)
    (out_dir / f'gillette_{tag}_stadium.scne.bin').write_bytes(new)
    by = {}
    for e in report:
        if 'material' in e:
            g = by.setdefault(e['group'], [0, 0, 0]); g[0] += 1; g[1] += e['vertices']; g[2] += e['window']
    summary = {'tag': tag, 'scne_sha256': hashlib.sha256(new).hexdigest(), 'changed_bytes': nd,
               'outside_allowed': no, 'outside_sample': sample, 'hidden_by_indices': hidden, 'jumbotrons': jm, 'glows': glows, 'steam_hidden': steam, 'boards': boards,
               'groups': {g: {'draws': v[0], 'vertices': v[1], 'windows': v[2]} for g, v in by.items()},
               'materials': {str(m): i for m, i in mats.items()}, 'edits': report}
    (out_dir / f'gillette_{tag}_edits.json').write_text(json.dumps(summary, indent=1, default=str))
    tmpl = (MD.SCAN / 'outer_0445' / 'crowdanchor.CDAN.part0.bin').read_bytes()
    if getattr(MD, 'ART_GROUPS', None):
        blk = texture_block(orig, d1)
        (out_dir / f'gillette_{tag}_block1.bin').write_bytes(blk)
        summary['block1_sha256'] = hashlib.sha256(blk).hexdigest()
    out = {}
    if lmrec is None:                                    # pre-GS9 path: one scene, flat lighting
        crowd, crep = GC.build(tmpl, GM.SEAT_SPANS, MD.LIT_UV)
        summary['crowd'] = crep
        (out_dir / f'gillette_{tag}_crowd.cdan.bin').write_bytes(crowd)
        rad = night_radiance((MD.SCAN / 'outer_1430' / 'stadium_radiance.TXTR.part1.bin').read_bytes())
        (out_dir / f'gillette_{tag}_night_radiance.bin').write_bytes(rad)
        for tod in MD.OUTERS:
            out[tod] = {('stadium', 'SCNE', 0): new, ('crowdanchor', 'CDAN', 0): crowd}
        out['night'][('stadium_radiance', 'TXTR', 1)] = rad
    else:                                                # GS9: per-time-of-day lighting
        import gillette_shade as SH
        SH.setup(parts, SH.banks_from_lamp_rows(GM.LAMP_ROWS))
        seat_pts = np.concatenate([np.array(r['front']) for r in GM.SEAT_SPANS])
        summary['flood_ref'] = SH.calibrate_flood(seat_pts)
        summary['sun'] = {k: list(v) for k, v in SH.SUN.items()}
        wall = [(q[0], q[1]) for q in GM.loop(0.0)]
        summary['tod'] = {}
        for tod, row in MD.SCAN_ROWS.items():
            sb = bytearray(new)
            apply_lightmap(sb, lmrec, tod)
            if tod == 'afternoon':                   # GS31: dusk -- lit interiors and lamps
                for m_, info in mats.items():
                    ah_ = getattr(MD, 'DUSK_HEX', {}).get(info['group'])
                    if ah_:
                        o_ = material_tint_offset(bytes(sb), m_)
                        t_ = srgb_lin(ah_) * MD.GAIN_OVERRIDE.get(info['group'], MD.K_GAIN) * 150.0 / np.maximum(np.array(info['texel_rgb'], float), 20.0)
                        struct.pack_into('>4f', sb, o_, *map(float, t_), 1.0)
            if tod == 'night':                       # GS22: night-only tint changes (glass darker, warm)
                for m_, info in mats.items():
                    nh_ = getattr(MD, 'NIGHT_HEX', {}).get(info['group'])
                    if nh_:                                  # GS30: night colour of lit interiors
                        o_ = material_tint_offset(bytes(sb), m_)
                        t_ = srgb_lin(nh_) * MD.K_GAIN * 150.0 / np.maximum(np.array(info['texel_rgb'], float), 20.0)
                        struct.pack_into('>4f', sb, o_, *map(float, t_), 1.0)
                        continue
                    sc_ = getattr(MD, 'NIGHT_TINT_SCALE', {}).get(info['group'])
                    if sc_:
                        o_ = material_tint_offset(bytes(sb), m_)
                        t_ = info['tint']
                        struct.pack_into('>4f', sb, o_, t_[0] * sc_[0], t_[1] * sc_[1], t_[2] * sc_[2], t_[3])
            sb = bytes(sb)
            nd_, no_, _ = verify(orig, sb, allowed)
            assert no_ == 0, (tod, no_)
            (out_dir / f'gillette_{tag}_{tod}_stadium.scne.bin').write_bytes(sb)
            crowd, crep = GC.build(tmpl, GM.SEAT_SPANS,
                                   lambda pts, tod=tod: SH.lm_uv(pts + np.array([0.0, 80.0, 0.0]), None, tod, role='crowd'))
            sd = MD.SCAN / f'outer_{row}'
            meta = (sd / 'stadium_aovis.TXTR.part0.bin').read_bytes()
            aov = SH.write_aovis_patch(meta, (sd / 'stadium_aovis.TXTR.part1.bin').read_bytes(), night=(tod == 'night'))
            gmeta = (sd / 'ground_aovis.TXTR.part0.bin').read_bytes()
            g0, g1 = SH.ground_maps(wall, tod)
            from ground_aovis_make import encode_dxn
            gnd = encode_dxn(gmeta, g0.round(), g1.round())
            sw = {('stadium', 'SCNE', 0): sb, ('crowdanchor', 'CDAN', 0): crowd,
                  ('stadium_aovis', 'TXTR', 1): aov, ('ground_aovis', 'TXTR', 1): gnd}
            if tod == 'night':
                sw[('stadium_radiance', 'TXTR', 1)] = SH.write_night_radiance((sd / 'stadium_radiance.TXTR.part1.bin').read_bytes())
            else:
                sw[('dry', 'StdS', 0)] = SH.write_stds((sd / 'dry.StdS.part0.bin').read_bytes(), tod,
                                                       (MD.SCAN / 'outer_0445' / 'dry.StdS.part0.bin').read_bytes())
            for k_, v_ in sw.items():
                (out_dir / f'gillette_{tag}_{tod}_{k_[0]}.{k_[1]}.part{k_[2]}.bin').write_bytes(v_)
            out[tod] = sw
            summary['tod'][tod] = {'changed_bytes': nd_, 'outside_allowed': no_, 'crowd': crep,
                                   'ground_shadow_frac': float((g1 > 64).mean())}
        summary['crowd'] = summary['tod']['day']['crowd']
    (out_dir / f'gillette_{tag}_edits.json').write_text(json.dumps(summary, indent=1, default=str))
    return out, summary


if __name__ == '__main__':
    ap = argparse.ArgumentParser()
    ap.add_argument('--tag', required=True)
    ap.add_argument('--out', default=str(HERE / 'out'))
    a = ap.parse_args()
    _, s = build(a.tag, Path(a.out) / a.tag)
    print(f"changed {s['changed_bytes']:,} bytes, outside allowed {s['outside_allowed']}")
    for g, v in s['groups'].items():
        print(f"  {g:11s} draws {v['draws']:3d} vertices {v['vertices']:6d} / windows {v['windows']:6d}")
    print('hidden by indices:', s['hidden_by_indices'])
    print('jumbotrons:', s['jumbotrons'])
    print('glows:', s['glows'])
    print('crowd:', s['crowd'])
    print('steam hidden:', s['steam_hidden'])
    print('boards:', s['boards'])
