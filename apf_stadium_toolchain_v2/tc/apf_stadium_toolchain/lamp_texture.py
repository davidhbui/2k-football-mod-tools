"""WM24: Landmark lamp texture 72 (512x256 DXT5) repainted as a Cleveland floodlight rack: 8 rows x 25 round
floodlights, each row on a dark steel rail, open (alpha 0) between lamps -- like the 1990s photo.
The bank quad is 28 m x 9 m, so each 20.5 x 32 px cell is ~1.12 x 1.12 m in the world."""
import numpy as np
from PIL import Image, ImageDraw
ROWS, COLS = 8, 25
W, H = 512, 256
SS = 4                                  # supersample


def paint():
    im = Image.new('RGBA', (W * SS, H * SS), (48, 50, 52, 0))
    d = ImageDraw.Draw(im)
    cw, ch = W * SS / COLS, H * SS / ROWS
    steel = (52, 54, 56, 255)
    for r in range(ROWS):
        y0 = r * ch
        # rail under the row + a thin top rail
        d.rectangle((0, y0 + ch * 0.86, W * SS, y0 + ch * 0.97), fill=steel)
        d.rectangle((0, y0 + ch * 0.02, W * SS, y0 + ch * 0.07), fill=steel)
        for c in range(COLS):
            cx, cy = (c + 0.5) * cw, y0 + ch * 0.45
            rx, ry = cw * 0.40, ch * 0.38
            d.rectangle((cx - cw * 0.06, cy, cx + cw * 0.06, y0 + ch * 0.9), fill=steel)          # yoke stem
            d.ellipse((cx - rx, cy - ry, cx + rx, cy + ry), fill=(128, 130, 132, 255))             # housing
            d.ellipse((cx - rx * 0.82, cy - ry * 0.82, cx + rx * 0.82, cy + ry * 0.82), fill=(205, 208, 210, 255))
            d.ellipse((cx - rx * 0.62, cy - ry * 0.62, cx + rx * 0.62, cy + ry * 0.62), fill=(244, 244, 236, 255))
            d.ellipse((cx - rx * 0.22, cy - ry * 0.22, cx + rx * 0.22, cy + ry * 0.22), fill=(255, 255, 250, 255))
    # side frame posts
    for x in (0, W * SS - 2.5 * SS):
        d.rectangle((x, 0, x + 2.5 * SS, H * SS), fill=steel)
    return im.resize((W, H), Image.LANCZOS)


if __name__ == '__main__':
    paint().save('/tmp/claude-0/lamp_rack.png')
