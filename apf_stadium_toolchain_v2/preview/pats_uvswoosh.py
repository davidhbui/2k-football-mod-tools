"""pats_uvswoosh.py IN.png OUT.png ROW0 COL0 W FLIP : swoosh painted straight into the sleeve islands' UV (left island at
cols COL0.., right island mirrored at 1023-col), B channel, never over the stripes or the logo."""
import sys, numpy as np
from PIL import Image, ImageDraw
src, dst = sys.argv[1], sys.argv[2]; r0, c0, W = map(int, sys.argv[3:6]); flip = int(sys.argv[6])
im = np.asarray(Image.open(src).convert('RGB')).copy(); R, G, Bm = im[..., 0] > 128, im[..., 1] > 128, im[..., 2] > 128
busy = R | G | Bm
P0 = [(0.0, 0.40), (0.05, 0.62), (0.12, 0.82), (0.22, 0.95), (0.34, 0.97), (0.48, 0.88), (0.66, 0.66), (0.84, 0.36), (1.0, 0.0),
      (0.70, 0.40), (0.52, 0.62), (0.36, 0.73), (0.25, 0.72), (0.16, 0.64), (0.10, 0.52), (0.05, 0.40)]
H = int(W * float(__import__("os").environ.get("SW_HR", "0.36"))); img = Image.new('L', (W, H), 0); ImageDraw.Draw(img).polygon([(x * (W - 1), y * (H - 1)) for x, y in P0], fill=255)
SW = np.asarray(img) > 128
_si = __import__("os").environ.get("SW_IMG")
if _si:                                          # official artwork: dark, opaque pixels = swoosh
    a_ = np.asarray(Image.open(_si).convert('RGBA')).astype(float); m_ = ((255 - a_[..., :3].mean(-1)) * a_[..., 3] / 255) / 255
    ys_, xs_ = np.nonzero(m_ > 0.5); m_ = m_[ys_.min():ys_.max() + 1, xs_.min():xs_.max() + 1]
    H = max(2, int(round(W * float(__import__("os").environ.get("SW_HR", m_.shape[0] / m_.shape[1])))))
    SW = np.asarray(Image.fromarray((m_ * 255).astype(np.uint8)).resize((W, H), Image.LANCZOS)) > int(255 * float(__import__("os").environ.get("SW_TH", "0.4")))
if flip & 1: SW = SW[:, ::-1]
if flip & 2: SW = SW[::-1, :]
ys, xs = np.nonzero(SW); n = 0
for side in (0, 1):
    rr = r0 + ys; cc = c0 + xs if side == 0 else 1023 - (c0 + xs)
    ok = ~busy[rr, cc]; Bm[rr[ok], cc[ok]] = True; n += ok.sum()
o = np.zeros_like(im); o[R, 0] = 255; o[G & ~R, 1] = 255; o[Bm & ~R & ~G, 2] = 255
Image.fromarray(o).save(dst); print('swoosh texels', n, 'size', SW.shape)
