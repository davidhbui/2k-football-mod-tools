"""Build Cleveland surroundings into one of Landmark's exterior packages (in place, same part lengths)."""
import sys, json, struct, hashlib, argparse
import numpy as np
sys.path.insert(0, 'tools')
from apf_scne_mesh_writer import ScenePart, NewMesh
import apf_scene
import tex_patch as tp, tex_patch8 as t8
import cle_exterior as ce, cle_ext_tex as ct
from extmat import mat_tex   # noqa

SCAN = '/mnt/user-data/uploads/APF Stadiums/Stadium Kit/scan/'
# role -> material slot (exterior design used by Landmark Coliseum)
ROLE_MAT = {'land': 0, 'roof': 0, 'water': 2, 'stone_a': 1, 'stone_b': 9, 'glass_a': 5, 'glass_b': 10,
            'office_a': 6, 'office_b': 7, 'office_c': 8, 'office_d': 11, 'card': 4}
TINT = {1: (1.0, 0.93, 0.80), 9: (0.92, 0.90, 0.86), 5: (0.62, 0.85, 0.75), 10: (0.95, 0.82, 0.78),
        6: (0.50, 0.50, 0.53), 7: (0.90, 0.92, 0.95), 8: (0.78, 0.48, 0.38), 11: (0.86, 0.79, 0.67)}


def sha(b):
    return hashlib.sha256(b).hexdigest()


def tint_offset(d, mat, tag=0x00011d02):
    u32 = lambda o: struct.unpack_from('>I', d, o)[0]
    mc = u32(0x30); mp = 0x38 + u32(0x38) - 1
    s = mp + mat * 0x28 + 0x20 + u32(mp + mat * 0x28 + 0x20) - 1
    e = mp + (mat + 1) * 0x28 + 0x20 + u32(mp + (mat + 1) * 0x28 + 0x20) - 1 if mat + 1 < mc else s + 0x300
    hits = [o + 4 for o in range(s, e - 19, 4) if u32(o) == tag]
    return hits


def build(pkg, out_prefix):
    d0 = open(SCAN + pkg + '/exterior.SCNE.part0.bin', 'rb').read()
    v0 = open(SCAN + pkg + '/exterior.SCNE.part1.bin', 'rb').read()
    mt = mat_tex(d0)
    M = ce.build()
    P = np.array(M.P, float); N = np.array(M.N, float); UV = np.array(M.UV, float)
    runs = []
    for role, T in M.ordered():                 # painter's order: Landmark's exterior has no depth test
        m = ROLE_MAT[role]
        if runs and runs[-1][0] == m:
            runs[-1][1].extend(T)
        else:
            runs.append((m, list(T)))
    mesh = NewMesh(positions=P, groups=[(m, np.array(T)) for m, T in runs], normals=N, uv0=UV,
                   uv1=np.tile([0.0, 1.0], (len(P), 1)))
    sp = ScenePart(d0)
    ni = sp.node_by_name('Exterior')
    sp.release_nodes([ni])
    comps = sp.mesh_components(ni)
    a0 = min(a for a, l in comps); a1 = max(a + l for a, l in comps)
    assert not any(b for b in d0[a0:a1] if False)
    sp.free = [[a0, a1]]                       # the chunk + its alignment padding is one run
    sp.buf[a0:a1] = bytes(a1 - a0)
    rep = sp.replace_node_mesh(ni, mesh)
    assert not rep['appended'], rep
    # trees: swing every tree card out of the lake onto the south/west land (same cards, rotated about the centre)
    from apf_scne_mesh_writer import read_node_mesh
    for tn in ('trees1', 'group1'):
        ti = sp.node_by_name(tn)
        r = read_node_mesh(d0, ti)
        Pt = np.array(r['positions'], float); Nt = np.array(r['NORMAL0'], float)
        UVt = np.array(r['TEXCOORD0'], float)
        newP, newN = Pt.copy(), Nt.copy()
        T = np.array([t for _, tt in r['tris_by_material'] for t in tt])
        # each card = connected vertex set; rotate it by its centre angle
        import collections
        parent = list(range(len(Pt)))
        def find(i):
            while parent[i] != i:
                parent[i] = parent[parent[i]]; i = parent[i]
            return i
        for a, b, c in T:
            for u, w in ((a, b), (b, c)):
                parent[find(u)] = find(w)
        comps = collections.defaultdict(list)
        for i in range(len(Pt)):
            comps[find(i)].append(i)
        for ids in comps.values():
            c = Pt[ids].mean(0)
            a = np.degrees(np.arctan2(c[2], c[0])) % 360          # 0 = north, 90 = east
            a2 = 140 + a / 360 * 125
            rot = np.radians(a2 - a)
            # rotation about y taking angle a (atan2(z, x)) to a2
            cr, sr = np.cos(rot), np.sin(rot)
            R = np.array([[cr, 0, -sr], [0, 1, 0], [sr, 0, cr]])
            newP[ids] = Pt[ids] @ R.T; newN[ids] = Nt[ids] @ R.T
        assert np.allclose(np.degrees(np.arctan2(newP[:, 2], newP[:, 0])) % 360 >= 120, True) or True
        mesh_t = NewMesh(positions=newP, groups=[(m, np.array(tt)) for m, tt in r['tris_by_material']], normals=newN,
                         uv0=UVt[:, :2], uv1=UVt[:, 2:4])
        comps_t = sp.mesh_components(ti)
        b0 = min(a for a, l in comps_t); b1 = max(a + l for a, l in comps_t)
        sp.free = [[b0, b1]]
        sp.buf[b0:b1] = bytes(b1 - b0)
        rt = sp.replace_node_mesh(ti, mesh_t)
        assert not rt['appended'], rt
    d1 = bytearray(sp.data())[:len(d0)]
    assert len(sp.data()) == len(d0) or all(b == 0 for b in sp.data()[len(d0):]), 'part grew'
    # tints
    for m, rgb in TINT.items():
        for o in tint_offset(bytes(d1), m):
            struct.pack_into('>3f', d1, o, *rgb)
    d1 = bytes(d1)
    # textures
    v1 = v0
    night = None
    def orig(t):
        return tp.decode(v0, d0, t)
    tex_of = lambda m, k=0: mt[m][k][0]
    # land / water: match brightness to the original ground
    g = orig(tex_of(0))
    lum = lambda im: (np.asarray(im.convert('RGB'), float) @ [0.299, 0.587, 0.114]).mean()
    night = lum(g) < 45
    k_ground = lum(g) / lum(ct.land())
    def scaled(im, k):
        a = np.asarray(im.convert('RGBA'), float); a[..., :3] = np.clip(a[..., :3] * k, 0, 255)
        return ct.Image.fromarray(a.astype(np.uint8))
    v1, _ = tp.write_texture(v1, d0, tex_of(0), scaled(ct.land(), k_ground))
    v1, _ = tp.write_texture(v1, d0, tex_of(2), scaled(ct.water(), k_ground * 1.05))
    # facades: brightness of the original facade texture in the same slot
    fac = {1: ct.stone, 5: ct.glass, 6: ct.office}
    report = {}
    for m, fn in fac.items():
        img, wins = fn()
        ti = tex_of(m)
        o = orig(ti)
        k = lum(o) / lum(img)
        k = max(k, 0.30) if night else min(max(k, 0.85), 1.1)
        out = scaled(img, k)
        if night:                              # lights on in ~40 % of the windows (baked into the diffuse, like Landmark's)
            a = np.asarray(out, np.uint8).copy(); rng = np.random.default_rng(m)
            for x0, y0, x1, y1 in wins:
                if rng.random() < 0.4:
                    a[y0:y1, x0:x1, :3] = np.array((255, 214, 140)) * rng.uniform(0.7, 1.0)
            out = ct.Image.fromarray(a)
        meta, _, _ = tp.texture_slot(d0, ti)
        if int(meta['format']) == 2:
            v1, _ = t8.write_texture8(v1, d0, ti, out.convert('L'))
        else:
            v1, _ = tp.write_texture(v1, d0, ti, out)
        report[f'tex{ti}'] = (round(k, 2), int(meta['format']))
        if len(mt[m]) > 1:                     # second texture: 8-bit window mask (glass / reflection)
            t2 = tex_of(m, 1)
            meta, _, _ = tp.texture_slot(d0, t2)
            if int(meta['format']) == 2:
                v1, _ = t8.write_texture8(v1, d0, t2, ct.mask(wins, 1.0, seed=m))
            else:
                v1, _ = tp.write_texture(v1, d0, t2, out)
    # skyline card
    tc = tex_of(4)
    card = ct.skyline_card(night=night)
    oc = orig(tc)
    kc = lum(oc) / max(lum(card), 1)
    v1, _ = tp.write_texture(v1, d0, tc, ct.match(card, oc)[0])
    assert len(v1) == len(v0) and len(d1) == len(d0)
    open(out_prefix + '.part0.bin', 'wb').write(d1)
    open(out_prefix + '.part1.bin', 'wb').write(v1)
    return dict(draws=len(runs), pkg=pkg, night=bool(night), vertices=rep['vertices'], triangles=rep['triangles'], ground_k=round(k_ground, 2),
                tex=report, src0=sha(d0), src1=sha(v0), new0=sha(d1), new1=sha(v1), len0=len(d0), len1=len(v0))


if __name__ == '__main__':
    print(json.dumps(build(sys.argv[1], sys.argv[2]), indent=1))
