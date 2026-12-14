"""WM73: night floodlight radiance for Cleveland's stands and crowd.

Landmark's night lighting adds a baked 'stadium_radiance' map (2048x1024 RGBA8, tiled, no mips, stored A,R,G,B)
sampled with the same lightmap UV as stadium_aovis.  Our geometry and crowd use one constant fully-lit lightmap
texel each, which is black in the night radiance map -> dark stands.  Paint a small patch around each texel.
"""
import sys, numpy as np
sys.path.insert(0, 'tools'); import apf_inner
SRC = '/mnt/user-data/uploads/APF Stadiums/Stadium Kit/scan/pkg_0800_night/stadium_radiance.TXTR.part1.bin'
PATCHES = {   # name: (texel x, texel y, half size, RGB)
    'stands': (64, 856, 12, (72, 66, 58)),     # LIT_UV 0800 = (0.03125, 0.8359375) -> structure, seats, roof, steel
    'crowd': (80, 740, 12, (118, 102, 84)),     # CLE_CROWD_LITUV night = texel (80, 740) centre
}


def build(out, patches=PATCHES):
    raw = bytearray(open(SRC, 'rb').read())
    for name, (cx, cy, r, rgb) in patches.items():
        for y in range(cy - r, cy + r):
            for x in range(cx - r, cx + r):
                o = apf_inner._tiled_2d_offset(x, y, 2048, 2)
                raw[o:o + 4] = bytes((0,) + tuple(rgb))
    open(out, 'wb').write(raw)
    return bytes(raw)


if __name__ == '__main__':
    d = build(sys.argv[1])
    m = dict(apf_inner.parse_txtr_metadata(open(SRC.replace('part1', 'part0'), 'rb').read()))
    w, h, rgba = apf_inner.decode_txtr_base_rgba(m, d)
    a = np.frombuffer(rgba, np.uint8).reshape(h, w, 4)
    for n, (cx, cy, r, rgb) in PATCHES.items():
        print(n, a[cy, cx], a[cy - r, cx - r], a[cy + r - 1, cx + r - 1])
