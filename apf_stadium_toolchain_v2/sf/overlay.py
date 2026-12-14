import sys, math
sys.path.insert(0, '/tmp/claude-0/sf')
import numpy as np
from PIL import Image, ImageDraw
from camsolve import solve
import soldier_model as sm

def overlay(photo, corners_img, out, scale=2):
    p = sm.P; sm.build()
    W2, L2 = 26.2, 56.7
    im = Image.open(photo).convert('RGB')
    f, err, P, C = solve([(W2, L2), (-W2, L2), (-W2, -L2), (W2, -L2)], corners_img, im.width, im.height)
    im = im.resize((im.width * scale, im.height * scale))
    d = ImageDraw.Draw(im)
    def line(pts3, col, w=2):
        q = [tuple(P(*pt) * scale) for pt in pts3]
        d.line(q, fill=col, width=w)
    pts, flags = sm.full_loop(p)
    yt = p['_YTOP']
    line([(fr[0], 1.4, fr[1]) for fr, _ in pts], (0, 255, 255))
    line([(rm[0], yt, rm[1]) for _, rm in pts], (255, 0, 255))
    for sx in (-1, 1):
        for pz in p['PAV_Z']:
            x0, x1 = sx * p['PAV_X'] - 7, sx * p['PAV_X'] + 7
            ytopp = p['_PAV_TOP'] - 3.4
            for y in (yt, ytopp):
                line([(x0, y, pz - 7), (x1, y, pz - 7), (x1, y, pz + 7), (x0, y, pz + 7), (x0, y, pz - 7)], (255, 220, 0))
            for (x, z) in ((x0, pz - 7), (x1, pz - 7), (x1, pz + 7), (x0, pz + 7)):
                line([(x, 0, z), (x, ytopp, z)], (255, 220, 0), 1)
        xb = sx * p['BOX_FRONT']
        line([(xb, p['_BOX_TOP'], p['BOX_Z0']), (xb, p['_BOX_TOP'], p['BOX_Z1'])], (255, 80, 0))
        # field outline for reference
    line([(26.2, 0, 56.7), (-26.2, 0, 56.7), (-26.2, 0, -56.7), (26.2, 0, -56.7), (26.2, 0, 56.7)], (0, 255, 0), 1)
    im.save(out)
    print(out, 'f', round(f), 'err', round(err, 3), 'cam', C.round(1))

if __name__ == '__main__':
    overlay('/tmp/claude-0/sf/3f1fafd7-image.png', [(313.3, 270), (236.7, 210), (470, 151.7), (556.7, 200)], '/tmp/claude-0/sf/ov_west.png')
    overlay('/tmp/claude-0/sf/41a5af45-image.png', [(323.75, 540.5), (460, 540.5), (470.5, 695.5), (311.25, 695.5)], '/tmp/claude-0/sf/ov_south.png', 1)
