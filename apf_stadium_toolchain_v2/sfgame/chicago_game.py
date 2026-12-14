"""SF57: build the Chicago surroundings (chicago_exterior.py) into the shared SUBURB exterior packages
(exterior_suburb_{dry,snow,night}: scan outers 0776 / 1335 / 1502, all the same layout: one node
'exterior_saved', 1,096 vertices, 9 draws, 8 materials, 6 textures).  No city uses the suburb set, and with the
SF55 surroundings patch the city-type path is never taken, so nothing else shows it; Metro's
exterior_generic05_* names are pointed at these packages by the installer.

Draw order = painter's order (the game draws the surroundings with no depth test, then the stadium over them):
  1. material 2 (tex 2, 1024 x 128, alpha): the distant skyline / lake horizon band at 740 m
  2. material 1 (tex 1, 512 x 256): ground ring, north half;  3. material 7 (tex 5, 512 x 256): south half
     (inner edge = just inside Soldier's outer wall, Cleveland WM81 rule; outer edge 740 m)
  4. material 3 (tex 3, 256 x 256 facade atlas): every building face that faces the stadium, far -> near
Same writer as Cleveland's ext_build (ScenePart.replace_node_mesh inside the freed mesh chunk; the part keeps its
length).  Textures: our own paintings (chicago_tex.py), brightness matched to the original slot like Cleveland.
"""
import sys, json, struct, hashlib, math
import numpy as np
sys.path.insert(0, '/home/claude/tc/apf_stadium_toolchain'); sys.path.insert(0, '/home/claude/tc/apf_stadium_toolchain/tools')
sys.path.insert(0, '/home/claude/sf'); sys.path.insert(0, '/home/claude/sfgame')
from apf_scne_mesh_writer import ScenePart, NewMesh
import tex_patch as tp
from extmat import mat_tex
import chicago_exterior as cx
import chicago_tex as ctx

SCAN = '/mnt/user-data/uploads/APF Stadiums/Stadium Kit/scan/'
PKGS = {'dry': ('exterior_0776', '0x7aabae36'), 'snow': ('exterior_1335', '0xd89d1028'), 'night': ('exterior_1502', '0xf03a1c3d')}
NODE = 'exterior_saved:Rural_exterior'
M_BAND, M_GN, M_GS, M_BLD = 2, 1, 7, 3
SKYLINE_BAND = False          # SF86: the 740 m skyline / horizon band is left out


def sha(b):
    return hashlib.sha256(b).hexdigest()


def tint_offsets(d, mat, tag=0x00011d02):
    u32 = lambda o: struct.unpack_from('>I', d, o)[0]
    mc = u32(0x30); mp = 0x38 + u32(0x38) - 1
    s = mp + mat * 0x28 + 0x20 + u32(mp + mat * 0x28 + 0x20) - 1
    e = mp + (mat + 1) * 0x28 + 0x20 + u32(mp + (mat + 1) * 0x28 + 0x20) - 1 if mat + 1 < mc else s + 0x300
    return [o + 4 for o in range(s, e - 19, 4) if u32(o) == tag]


def geometry():
    """-> P (cm), N, UV, runs [(material, tris)] in draw order, stats."""
    parts, meta = cx.build()
    P, N, UV = [], [], []
    runs = []

    def add(pts, nrm, uvs):
        b = len(P)
        for p, uv in zip(pts, uvs):
            P.append(np.asarray(p, float) * 100.0); N.append(nrm); UV.append(uv)
        return b

    # 1. band: vertical ring, faces the centre.  SF86 (user: "remove the skyline wrap, it doesn't show well in game"):
    # off -- no draw uses material 2 any more; the modelled Loop buildings, ground and lake stay.
    if SKYLINE_BAND:
        bv, bi, buv = parts['band']
        b0 = len(P)
        for p, uv in zip(bv, buv):
            n = -np.array([p[0], 0.0, p[2]]); n /= np.linalg.norm(n)
            P.append(np.asarray(p, float) * 100.0); N.append(n); UV.append(tuple(uv))
        runs.append((M_BAND, [tuple(int(x) + b0 for x in bi[k:k + 3]) for k in range(0, len(bi), 3)]))
    # 2./3. ground halves: separate vertices per half (each half has its own texture, v rescaled)
    gv, gi, guv = parts['ground']
    T = gi.reshape(-1, 3)
    for half, mat in ((0, M_GN), (1, M_GS)):
        tris = [t for t in T if (gv[t][:, 2].mean() >= 0) == (half == 0)]
        vid = sorted({int(v) for t in tris for v in t})
        remap = {}
        for v in vid:
            u, vv = guv[v]
            v2 = vv * 2.0 if half == 0 else vv * 2.0 - 1.0          # north half: v 0..0.5 -> 0..1; south 0.5..1 -> 0..1
            remap[v] = len(P)
            P.append(np.asarray(gv[v], float) * 100.0); N.append(np.array([0.0, 1.0, 0.0])); UV.append((u, min(max(v2, 0.0), 1.0)))
        runs.append((mat, [tuple(remap[int(v)] for v in t) for t in tris]))
    # 4. buildings: faces toward the stadium (+ roofs), far -> near
    faces = meta['faces']
    quads = []
    kept = culled = 0
    for g in range(0, len(faces), 5):
        box = faces[g:g + 5]
        roof = np.array(box[4][2]); cen = roof.mean(0)
        for k, kind, c4 in box:
            c = np.array(c4, float); fc = c.mean(0)
            style = k[2:] if k.startswith('b_') else 'white'
            if kind == 'side':
                out = fc - cen; out[1] = 0.0
                if np.linalg.norm(out) < 1e-6:
                    continue
                out /= np.linalg.norm(out)
                to = -fc.copy(); to[1] = 0.0; to /= np.linalg.norm(to) + 1e-9
                if out @ to <= 0.02:
                    culled += 1
                    continue
                u0, v0, u1, v1 = ctx.tile_uv(style, 'side' if k.startswith('b_') else 'roof')
                uv = [(u0, v1), (u1, v1), (u1, v0), (u0, v0)]
                nrm = out
            else:
                u0, v0, u1, v1 = ctx.tile_uv(style, 'roof')
                uv = [(u0, v0), (u1, v0), (u1, v1), (u0, v1)]
                nrm = np.array([0.0, 1.0, 0.0])
            kept += 1
            quads.append((float(np.hypot(fc[0], fc[2])), c, uv, nrm))
    quads.sort(key=lambda q: -q[0])
    btris = []
    for _, c, uv, nrm in quads:
        b = add(c, nrm, uv)
        t1, t2 = (b, b + 1, b + 2), (b, b + 2, b + 3)
        # front face toward the viewer: cross(b - a, c - a) along nrm
        Pa = np.array(P[b:b + 4])
        if np.cross(Pa[1] - Pa[0], Pa[2] - Pa[0]) @ nrm < 0:
            t1, t2 = (b, b + 2, b + 1), (b, b + 3, b + 2)
        btris += [t1, t2]
    runs.append((M_BLD, btris))
    # ground + band winding: up / inward
    for mat, tris in [r for r in runs if r[0] != M_BLD]:
        for i, t in enumerate(tris):
            a, b_, c_ = (np.array(P[x]) for x in t)
            n = np.array(N[t[0]])
            if np.cross(b_ - a, c_ - a) @ n < 0:
                tris[i] = (t[0], t[2], t[1])
    stats = {'vertices': len(P), 'faces_kept': kept, 'faces_culled': culled,
             'runs': [(m, len(t)) for m, t in runs]}
    return np.array(P), np.array(N), np.array(UV), runs, stats


def lum(im):
    return (np.asarray(im.convert('RGB'), float) @ [0.299, 0.587, 0.114]).mean()


def matched(img, orig, lo=0.6, hi=1.6):
    """scale img's RGB so its mean luminance (over opaque texels) is that of the original slot texture."""
    a = np.asarray(img.convert('RGBA'), float); o = np.asarray(orig.convert('RGBA'), float)
    ma, mo = a[..., 3] > 128, o[..., 3] > 128
    la = (a[ma][:, :3] @ [0.299, 0.587, 0.114]).mean(); lo_ = (o[mo][:, :3] @ [0.299, 0.587, 0.114]).mean() if mo.any() else la
    k = float(np.clip(lo_ / max(la, 1), lo, hi))
    a[..., :3] = np.clip(a[..., :3] * k, 0, 255)
    return ctx.Image.fromarray(a.astype(np.uint8), 'RGBA'), k


def build(variant, out_prefix):
    pkg, _ = PKGS[variant]
    d0 = open(SCAN + pkg + '/exterior.SCNE.part0.bin', 'rb').read()
    v0 = open(SCAN + pkg + '/exterior.SCNE.part1.bin', 'rb').read()
    mt = mat_tex(d0)
    P, N, UV, runs, stats = geometry()
    mesh = NewMesh(positions=P, groups=[(m, np.array(t)) for m, t in runs], normals=N, uv0=UV,
                   uv1=np.tile([0.0, 1.0], (len(P), 1)))
    sp = ScenePart(d0)
    ni = sp.node_by_name(NODE)
    sp.release_nodes([ni])
    comps = sp.mesh_components(ni)
    a0 = min(a for a, l in comps); a1 = max(a + l for a, l in comps)
    sp.free = [[a0, a1]]
    sp.buf[a0:a1] = bytes(a1 - a0)
    rep = sp.replace_node_mesh(ni, mesh)
    assert not rep['appended'], rep
    data = sp.data()
    assert len(data) == len(d0) or all(b == 0 for b in data[len(d0):]), 'part grew'
    d1 = bytearray(data[:len(d0)])
    # neutral tints on the materials we use (the textures carry the colour)
    for m in (M_BAND, M_GN, M_GS, M_BLD):
        for o in tint_offsets(bytes(d1), m):
            struct.pack_into('>3f', d1, o, 1.0, 1.0, 1.0)
    d1 = bytes(d1)
    # textures, brightness matched to the original slot of this variant
    tex_of = lambda m: mt[m][0][0]
    orig = lambda t: tp.decode(v0, d0, t)
    gn, gs = ctx.ground(variant)
    imgs = {tex_of(M_BAND): ctx.band(variant), tex_of(M_GN): gn, tex_of(M_GS): gs, tex_of(M_BLD): ctx.atlas(variant)}
    v1 = v0; ks = {}
    # one brightness factor for both ground halves (no seam at the east-west line), from both original slots
    def L(im):
        a = np.asarray(im.convert('RGBA'), float); m = a[..., 3] > 128
        return (a[m][:, :3] @ [0.299, 0.587, 0.114]).mean()
    kg = float(np.clip((L(orig(tex_of(M_GN))) + L(orig(tex_of(M_GS)))) / (L(gn) + L(gs)), 0.8, 1.2))
    for t, img in imgs.items():
        if t in (tex_of(M_BAND), tex_of(M_BLD)):         # keep our own colours for the skyline and facades
            out, k = img, 1.0
        else:
            a = np.asarray(img.convert('RGBA'), float); a[..., :3] = np.clip(a[..., :3] * kg, 0, 255)
            out, k = ctx.Image.fromarray(a.astype(np.uint8), 'RGBA'), kg
        meta, _, _ = tp.texture_slot(d0, t)
        assert out.size == (int(meta['width']), int(meta['height'])), (t, out.size)
        v1, _ = tp.write_texture(v1, d0, t, out)
        ks[t] = round(k, 2)
    assert len(v1) == len(v0) and len(d1) == len(d0)
    open(out_prefix + '.part0.bin', 'wb').write(d1)
    open(out_prefix + '.part1.bin', 'wb').write(v1)
    return dict(variant=variant, pkg=pkg, stats=stats, written=rep, tex_k=ks, src0=sha(d0), src1=sha(v0),
                new0=sha(d1), new1=sha(v1), len0=len(d0), len1=len(v0))


if __name__ == '__main__':
    P, N, UV, runs, stats = geometry()
    print(json.dumps(stats))


def build_all(tag, out):
    """SF57: the three suburb packages + their recipes into the build folder.  -> [(recipe path, report)]"""
    import os
    res = []
    for variant, (pkg, nid) in PKGS.items():
        o = pkg.split('_')[1]
        stem = f'{out}/chicago_surroundings_{tag}_{o}'
        r = build(variant, stem)
        os.replace(stem + '.part0.bin', stem + '.scne.bin')
        os.replace(stem + '.part1.bin', stem + '_tex.bin')
        rec = {'schema': 'apf2k8_stadium_scne_replacement/v1', 'outer_name_id': nid, 'inner_name': 'exterior',
               'inner_type': 'SCNE', 'source_part_sha256': r['src0'], 'source_part_length': r['len0'],
               'new_part_file': os.path.basename(stem + '.scne.bin'), 'new_part_sha256': r['new0'],
               'new_part_length': r['len0'],
               'description': f'Chicago 1993 surroundings {tag.upper()} ({variant}) in the shared suburb exterior {o} '
                              f'(Metro Stadium reads it as exterior_generic05_{variant})',
               'look_for': 'Chicago skyline to the north, Lake Michigan to the east, Grant Park lawn and lots; '
                           'the ground runs right up to Soldier Field with no empty ring.',
               'extra_parts': [{'inner_name': 'exterior', 'inner_type': 'SCNE', 'block': 1, 'source_sha256': r['src1'],
                                'new_file': os.path.basename(stem + '_tex.bin'), 'new_sha256': r['new1']}]}
        rfn = stem + '.json'
        json.dump(rec, open(rfn, 'w'), indent=1)
        res.append((rfn, r))
    return res
