"""SF65: inside of the skyboxes (our own painting), seen through Metro's glass: two boxes side by side
(each 128 px = one 3.8 m box), full height = floor to ceiling.  Ceiling with light panels, warm-lit back wall
(a TV / a picture), a wood counter, a row of seated fans (Bears navy / orange and others), a dark carpet, and the
partition walls at the box edges.  -> Metro texture 74 (material 79's, copied onto material 18).  256 x 256, tiles in u.
"""
import numpy as np
from PIL import Image, ImageDraw, ImageFilter

S = 4


def paint(seed=21):
    W, H = 256 * S, 256 * S
    rng = np.random.default_rng(seed)
    im = Image.new('RGB', (W, H), (60, 52, 44)); d = ImageDraw.Draw(im)
    bw = W // 2
    shirts = [(24, 34, 70), (200, 90, 30), (235, 235, 230), (30, 36, 80), (120, 30, 30), (60, 90, 140), (215, 120, 40),
              (40, 40, 44), (160, 160, 150)]
    skin = [(225, 186, 150), (190, 140, 105), (140, 96, 66), (236, 200, 170), (110, 75, 52)]
    for b in range(2):
        x0 = b * bw
        y_ceil, y_wall, y_cnt, y_seat, y_floor = int(H * 0.09), int(H * 0.56), int(H * 0.66), int(H * 0.70), int(H * 0.92)
        d.rectangle([x0, 0, x0 + bw, y_ceil], fill=(196, 192, 182))                      # ceiling
        for lx in (0.28, 0.72):                                                          # light panels
            cx = x0 + bw * lx
            d.rectangle([cx - bw * 0.12, H * 0.02, cx + bw * 0.12, H * 0.06], fill=(255, 250, 225))
        wall = (152, 128, 94) if b == 0 else (136, 122, 106)        # SF82 (user): darker tan walls (were 214,196,160 / 196,184,168)
        d.rectangle([x0, y_ceil, x0 + bw, y_wall], fill=wall)                            # back wall, warm light
        for k in range(8):                                                               # light falloff from the panels
            yy = y_ceil + k * (y_wall - y_ceil) // 8
            shade = tuple(int(c * (1.0 - 0.025 * k)) for c in wall)
            d.rectangle([x0, yy, x0 + bw, yy + (y_wall - y_ceil) // 8], fill=shade)
        if b == 0:                                                                       # TV on the back wall
            d.rectangle([x0 + bw * 0.36, H * 0.20, x0 + bw * 0.66, H * 0.36], fill=(20, 20, 24))
            d.rectangle([x0 + bw * 0.375, H * 0.215, x0 + bw * 0.645, H * 0.345], fill=(60, 120, 70))
        else:                                                                            # framed picture + pennant
            d.rectangle([x0 + bw * 0.22, H * 0.20, x0 + bw * 0.48, H * 0.38], fill=(90, 70, 50))
            d.rectangle([x0 + bw * 0.24, H * 0.22, x0 + bw * 0.46, H * 0.36], fill=(150, 160, 170))
            d.polygon([(x0 + bw * 0.6, H * 0.22), (x0 + bw * 0.86, H * 0.27), (x0 + bw * 0.6, H * 0.32)], fill=(20, 30, 70))
        d.rectangle([x0, y_wall, x0 + bw, y_cnt], fill=(116, 78, 46))                     # wood counter
        d.rectangle([x0, y_wall, x0 + bw, y_wall + int(H * 0.012)], fill=(150, 110, 70))
        d.rectangle([x0, y_cnt, x0 + bw, y_floor], fill=(70, 56, 46))                     # below the counter / chairs zone
        # seated fans: heads and shoulders above chair backs, facing the field (away from us we see the backs)
        n = int(rng.integers(3, 6))
        xs = np.linspace(x0 + bw * 0.14, x0 + bw * 0.86, n) + rng.normal(0, bw * 0.02, n)
        for x in xs:
            if rng.random() < 0.12:
                continue                                                                 # an empty chair
            sh = shirts[int(rng.integers(len(shirts)))]; sk = skin[int(rng.integers(len(skin)))]
            hw = bw * rng.uniform(0.075, 0.095)
            ys = y_seat + rng.uniform(-0.02, 0.02) * H
            d.rounded_rectangle([x - hw, ys, x + hw, y_floor], int(hw * 0.5), fill=sh)       # shoulders / back
            hr = hw * 0.55
            hc = ys - hr * 0.9
            d.ellipse([x - hr, hc - hr, x + hr, hc + hr], fill=sk)
            if rng.random() < 0.5:                                                       # hair / cap
                d.chord([x - hr, hc - hr, x + hr, hc + hr * 0.3], 180, 360,
                        fill=[(40, 30, 20), (20, 30, 70), (200, 90, 30), (90, 70, 40)][int(rng.integers(4))])
            d.rectangle([x - hw * 1.15, y_floor - (y_floor - y_seat) * 0.35, x + hw * 1.15, y_floor], fill=(38, 34, 34))  # chair back
        d.rectangle([x0, y_floor, x0 + bw, H], fill=(48, 44, 52))                        # carpet
        d.rectangle([x0, 0, x0 + int(bw * 0.035), H], fill=(150, 144, 134))               # partition walls
        d.rectangle([x0 + bw - int(bw * 0.035), 0, x0 + bw, H], fill=(128, 122, 114))
    im = im.filter(ImageFilter.GaussianBlur(S * 0.5))
    a = np.asarray(im, float) + np.random.default_rng(seed + 1).normal(0, 2.0, (H, W, 1))
    return Image.fromarray(np.clip(a, 0, 255).astype(np.uint8)).resize((256, 256), Image.LANCZOS).convert('RGBA')


if __name__ == '__main__':
    paint().resize((512, 512), Image.NEAREST).save('/tmp/claude-0/-home-claude/89055754-66ea-552f-a779-65fac8ae972b/scratchpad/lux_room.png')
