"""Export soldier_model to GLB (one node per part, flat colours, metres, Y up) and OBJ."""
import json, struct, sys
import numpy as np
import soldier_model as sm

def export(path_glb, path_obj):
    m = sm.build(); arr = m.arrays(); uvs = m.uv_arrays()      # SF44: seats carry per-seat UVs (one seat per repeat)
    bin_ = bytearray(); views = []; accs = []; meshes = []; nodes = []; mats = []
    for name, (v, i) in sorted(arr.items()):
        c = sm.COLORS.get(name, '#888888') if name not in ('sb_face', 'vb_face') else '#1d2a44'
        rgb = [int(c[k:k + 2], 16) / 255 for k in (1, 3, 5)]
        mats.append(dict(name=name, pbrMetallicRoughness=dict(baseColorFactor=rgb + [1], metallicFactor=0, roughnessFactor=0.9), doubleSided=True))
        for data, target in ((v.astype('<f4').tobytes(), 34962), (i.astype('<u4').tobytes(), 34963)):
            while len(bin_) % 4: bin_.append(0)
            views.append(dict(buffer=0, byteOffset=len(bin_), byteLength=len(data), target=target)); bin_ += data
        accs.append(dict(bufferView=len(views) - 2, componentType=5126, count=len(v), type='VEC3', min=v.min(0).tolist(), max=v.max(0).tolist()))
        accs.append(dict(bufferView=len(views) - 1, componentType=5125, count=len(i), type='SCALAR'))
        att = dict(POSITION=len(accs) - 2); ind = len(accs) - 1
        if name in uvs and len(uvs[name]) == len(v):
            data = uvs[name].astype('<f4').tobytes()
            while len(bin_) % 4: bin_.append(0)
            views.append(dict(buffer=0, byteOffset=len(bin_), byteLength=len(data), target=34962)); bin_ += data
            accs.append(dict(bufferView=len(views) - 1, componentType=5126, count=len(v), type='VEC2')); att['TEXCOORD_0'] = len(accs) - 1
        meshes.append(dict(name=name, primitives=[dict(attributes=att, indices=ind, material=len(mats) - 1)]))
        nodes.append(dict(name=name, mesh=len(meshes) - 1))
    while len(bin_) % 4: bin_.append(0)
    gj = dict(asset=dict(version='2.0', generator='soldier_model.py'), scene=0, scenes=[dict(nodes=list(range(len(nodes))))],
              nodes=nodes, meshes=meshes, materials=mats, accessors=accs, bufferViews=views, buffers=[dict(byteLength=len(bin_))])
    js = json.dumps(gj).encode()
    while len(js) % 4: js += b' '
    with open(path_glb, 'wb') as f:
        f.write(struct.pack('<III', 0x46546C67, 2, 12 + 8 + len(js) + 8 + len(bin_)))
        f.write(struct.pack('<II', len(js), 0x4E4F534A)); f.write(js)
        f.write(struct.pack('<II', len(bin_), 0x004E4942)); f.write(bin_)
    with open(path_obj, 'w') as f:
        f.write('# Soldier Field 1993 (soldier_model.py), metres, Y up, +z north, +x west\n')
        base = 1
        for name, (v, i) in sorted(arr.items()):
            f.write(f'o {name}\n')
            f.writelines(f'v {x:.3f} {y:.3f} {z:.3f}\n' for x, y, z in v)
            t = i.reshape(-1, 3) + base
            if name in uvs and len(uvs[name]) == len(v):
                f.writelines(f'vt {a:.4f} {1 - b:.4f}\n' for a, b in uvs[name])
                f.writelines(f'f {a}/{a} {b}/{b} {c}/{c}\n' for a, b, c in t)
            else:
                f.writelines(f'vt 0 0\n' for _ in v)
                f.writelines(f'f {a}/{a} {b}/{b} {c}/{c}\n' for a, b, c in t)
            base += len(v)

if __name__ == '__main__':
    export(sys.argv[1], sys.argv[2])
