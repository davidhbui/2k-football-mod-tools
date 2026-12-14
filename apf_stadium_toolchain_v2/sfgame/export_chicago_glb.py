"""SF57: export the in-game Chicago surroundings (exactly the geometry chicago_game.py writes) as a textured GLB
(metres, Y up, +x west, +z north; 4 materials with our own painted textures embedded)."""
import io, json, struct, sys
import numpy as np
sys.path.insert(0, '/home/claude/sfgame'); sys.path.insert(0, '/home/claude/sf')
import chicago_game as cg, chicago_tex as ctx

def export(path, variant='dry'):
    P, N, UV, runs, stats = cg.geometry()
    P = P / 100.0
    gn, gs = ctx.ground(variant)
    imgs = {cg.M_BAND: ('band', ctx.band(variant), True), cg.M_GN: ('ground_north', gn, False),
            cg.M_GS: ('ground_south', gs, False), cg.M_BLD: ('facades', ctx.atlas(variant), False)}
    bin_ = bytearray(); views = []; accs = []; prims = []; mats = []; images = []; textures = []
    def add(data, target=None):
        while len(bin_) % 4: bin_.append(0)
        v = dict(buffer=0, byteOffset=len(bin_), byteLength=len(data))
        if target: v['target'] = target
        views.append(v); bin_.extend(data); return len(views) - 1
    for m, tris in runs:
        T = np.array(tris, np.uint32)
        used = np.unique(T); remap = {int(o): k for k, o in enumerate(used)}
        v = P[used].astype('<f4'); n = N[used].astype('<f4'); uv = UV[used].astype('<f4')
        idx = np.vectorize(remap.get)(T).astype('<u4')
        a = []
        for data, typ, extra in ((v, 'VEC3', dict(min=v.min(0).tolist(), max=v.max(0).tolist())), (n, 'VEC3', {}), (uv, 'VEC2', {})):
            accs.append(dict(bufferView=add(data.tobytes(), 34962), componentType=5126, count=len(data), type=typ, **extra)); a.append(len(accs) - 1)
        accs.append(dict(bufferView=add(idx.tobytes(), 34963), componentType=5125, count=idx.size, type='SCALAR'))
        name, img, alpha = imgs[m]
        b = io.BytesIO(); img.save(b, 'PNG')
        images.append(dict(name=name, mimeType='image/png', bufferView=add(b.getvalue())))
        textures.append(dict(source=len(images) - 1))
        mat = dict(name=name, doubleSided=True, pbrMetallicRoughness=dict(baseColorTexture=dict(index=len(textures) - 1), metallicFactor=0, roughnessFactor=1))
        if alpha: mat.update(alphaMode='MASK', alphaCutoff=0.5)
        mats.append(mat)
        prims.append(dict(attributes=dict(POSITION=a[0], NORMAL=a[1], TEXCOORD_0=a[2]), indices=len(accs) - 1, material=len(mats) - 1))
    while len(bin_) % 4: bin_.append(0)
    gj = dict(asset=dict(version='2.0', generator='chicago_game.py SF57'), scene=0, scenes=[dict(nodes=[0])],
              nodes=[dict(name='chicago_surroundings', mesh=0)], meshes=[dict(name='chicago_surroundings', primitives=prims)],
              materials=mats, textures=textures, images=images, samplers=[], accessors=accs, bufferViews=views,
              buffers=[dict(byteLength=len(bin_))])
    del gj['samplers']
    js = json.dumps(gj).encode()
    while len(js) % 4: js += b' '
    out = struct.pack('<III', 0x46546C67, 2, 12 + 8 + len(js) + 8 + len(bin_)) + struct.pack('<II', len(js), 0x4E4F534A) + js + struct.pack('<II', len(bin_), 0x004E4942) + bytes(bin_)
    open(path, 'wb').write(out)
    return stats

if __name__ == '__main__':
    for v in ('dry', 'snow', 'night'):
        print(v, export(f'/mnt/user-data/outputs/sf/kit57/Chicago_Surroundings_SF57_{v}.glb', v))
