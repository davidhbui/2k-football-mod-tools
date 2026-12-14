"""SF62: 'SOLDIER FIELD' banner over the scoreboard (our own painting), in the style of Metro's panels: dark field,
yellow rounded frame, dot-matrix lettering.  It goes into the unused top strip of Metro texture 19 (whose
DOWN/TO GO/BALL ON/QTR/clock panel at px 32-352 x 197-453 stays as it is; Metro's frame textures in the rest are
not drawn by Soldier).  REGION = (x0, y0, x1, y1) px of the 512 x 512 texture, aspect = the banner's on the board."""
import numpy as np
from PIL import Image, ImageDraw, ImageFont

REGION = (0, 8, 512, 88)          # 512 x 80 px  (board banner 28.16 x 4.4 m)
TEXT = 'SOLDIER FIELD'
F = '/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf'


def banner(w=512, h=80, scale=4):
    W, H = w * scale, h * scale
    im = Image.new('RGB', (W, H), (6, 6, 6)); d = ImageDraw.Draw(im)
    d.rounded_rectangle([2 * scale, 2 * scale, W - 2 * scale, H - 2 * scale], 9 * scale, fill=(16, 16, 12),
                        outline=(228, 196, 36), width=4 * scale)
    d.rectangle([9 * scale, 9 * scale, W - 9 * scale, H - 9 * scale], fill=(9, 9, 7))
    # lettering mask, then sampled on a dot grid (like the HOME / AWAY panels)
    m = Image.new('L', (W, H), 0); dm = ImageDraw.Draw(m)
    size = int(H * 0.62)
    f = ImageFont.truetype(F, size)
    while dm.textlength(TEXT, font=f) > W - 40 * scale:
        size -= 2; f = ImageFont.truetype(F, size)
    dm.text((W / 2, H / 2 + 1 * scale), TEXT, fill=255, font=f, anchor='mm')
    M = np.asarray(m) > 128
    pitch = 3.0 * scale; r = 1.15 * scale
    for y in np.arange(12 * scale, H - 11 * scale, pitch):
        for x in np.arange(12 * scale, W - 11 * scale, pitch):
            on = M[int(y), int(x)]
            col = (250, 244, 214) if on else (34, 34, 28)
            d.ellipse([x - r, y - r, x + r, y + r], fill=col)
    return im.resize((w, h), Image.LANCZOS)


def into(tex):
    """paste the banner into REGION of a decoded 512 x 512 texture 19 (PIL image), returns RGB image."""
    im = tex.convert('RGB').copy()
    x0, y0, x1, y1 = REGION
    im.paste(banner(x1 - x0, y1 - y0), (x0, y0))
    return im


def uv():
    x0, y0, x1, y1 = REGION
    return (x0 + 1) / 512, (x1 - 1) / 512, (y0 + 1) / 512, (y1 - 1) / 512


if __name__ == '__main__':
    banner().save('/tmp/claude-0/-home-claude/89055754-66ea-552f-a779-65fac8ae972b/scratchpad/banner.png')
