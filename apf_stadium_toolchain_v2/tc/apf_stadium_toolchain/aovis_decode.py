import sys, numpy as np
sys.path.insert(0, 'tools'); import apf_inner
from PIL import Image

def decode_dxn(meta_bytes, data):
    m = dict(apf_inner.parse_txtr_metadata(meta_bytes)); m['format'] = 20
    w, h, rgba = apf_inner.decode_txtr_base_rgba(m, data)
    c0 = np.frombuffer(rgba, np.uint8).reshape(h, w, 4)[:, :, 3].copy()
    sw = bytearray(data)
    a = np.frombuffer(sw, np.uint8).reshape(-1, 16)
    b = np.concatenate([a[:, 8:], a[:, :8]], 1).tobytes()
    w, h, rgba = apf_inner.decode_txtr_base_rgba(m, b)
    c1 = np.frombuffer(rgba, np.uint8).reshape(h, w, 4)[:, :, 3].copy()
    return c0, c1

if __name__ == '__main__':
    S = "/mnt/user-data/uploads/APF Stadiums/Stadium Kit/scan"
    ims = []
    for p in ['pkg_0472_day', 'pkg_0258_afternoon', 'pkg_0800_night', 'outer_0014']:
        c0, c1 = decode_dxn(open(f'{S}/{p}/ground_aovis.TXTR.part0.bin', 'rb').read(), open(f'{S}/{p}/ground_aovis.TXTR.part1.bin', 'rb').read())
        np.save(f'gao_{p}.npy', np.stack([c0, c1]))
        print(p, 'c0 mean', c0.mean().round(1), 'min', c0.min(), 'max', c0.max(), '| c1 mean', c1.mean().round(1), c1.min(), c1.max())
        ims.append(np.hstack([c0, c1]))
    Image.fromarray(np.vstack([np.hstack(ims[:2]), np.hstack(ims[2:])])).resize((2048, 1024)).save('/tmp/claude-0/ground_aovis.png')
