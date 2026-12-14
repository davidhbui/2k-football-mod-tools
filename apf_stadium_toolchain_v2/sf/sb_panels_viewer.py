"""SF61: the viewer's own stand-in paintings of the scoreboard panels (the game uses Metro's textures in place;
these are drawn here so no game art goes into the published viewer).  Same UV layouts as the game:
homeaway(): 256 x 256, HOME panel top half, AWAY bottom half.  clock(): 512 x 512, panel in px 32-352 x 197-453."""
from PIL import Image, ImageDraw, ImageFont
import numpy as np
F = '/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf'
YEL = (226, 196, 40); DARK = (18, 18, 14); DOT = (70, 70, 60)

def cells(d, x0, y0, w, h, n=1, gap=4):
    cw = (w - gap * (n - 1)) / n
    for i in range(n):
        x = x0 + i * (cw + gap)
        d.rectangle([x, y0, x + cw, y0 + h], fill=(8, 8, 6))
        for yy in np.arange(y0 + 3, y0 + h - 2, max(3, h / 9)):
            for xx in np.arange(x + 3, x + cw - 2, max(3, cw / 6)):
                d.ellipse([xx - 1.2, yy - 1.2, xx + 1.2, yy + 1.2], fill=DOT)

def homeaway():
    im = Image.new('RGB', (256, 256), (6, 6, 6)); d = ImageDraw.Draw(im)
    f = ImageFont.truetype(F, 26)
    for k, label in enumerate(('HOME', 'AWAY')):
        y = k * 128
        d.rounded_rectangle([22, y + 8, 234, y + 120], 10, fill=DARK, outline=YEL, width=5)
        d.rectangle([38, y + 16, 218, y + 46], fill=(10, 10, 8))
        d.text((128, y + 31), label, fill=(235, 230, 200), font=f, anchor='mm')
        cells(d, 76, y + 52, 104, 58, n=2)
    return im

def clock():
    im = Image.new('RGB', (512, 512), (10, 10, 10)); d = ImageDraw.Draw(im)
    d.rectangle([32, 197, 352, 453], fill=DARK)
    f = ImageFont.truetype(F, 22)
    for txt, x, y in (('DOWN', 110, 218), ('TO GO', 286, 218), ('BALL ON', 110, 290), ('QTR.', 288, 290)):
        d.text((x, y), txt, fill=YEL, font=f, anchor='mm')
    cells(d, 94, 236, 34, 34); cells(d, 252, 236, 70, 34, n=2)
    cells(d, 72, 309, 72, 34, n=2); cells(d, 271, 309, 34, 34)
    d.rounded_rectangle([66, 362, 320, 446], 10, fill=DARK, outline=YEL, width=5)
    cells(d, 78, 372, 98, 64, n=2); cells(d, 208, 372, 98, 64, n=2)
    d.ellipse([188, 390, 196, 398], fill=DOT); d.ellipse([188, 412, 196, 420], fill=DOT)
    import sys; sys.path.insert(0, '/home/claude/sfgame')
    import banner_texture                       # SF62: the banner (our own painting, same as in the game)
    return banner_texture.into(im)

if __name__ == '__main__':
    homeaway().save('/tmp/claude-0/-home-claude/89055754-66ea-552f-a779-65fac8ae972b/scratchpad/v_ha.png')
    clock().save('/tmp/claude-0/-home-claude/89055754-66ea-552f-a779-65fac8ae972b/scratchpad/v_clk.png')
