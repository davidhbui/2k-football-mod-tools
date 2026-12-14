"""Seahawks helmet (photo reference): wide crown panel of small tonal feather marks, full width over the crown/front,
tapering to a point at the back.  R = feather marks (tonal colour), base = navy.  sea_helmet2.py OUT.png"""
import sys, numpy as np
from PIL import Image
hw, hh = 256, 1024
u = np.arange(hw)[None, :] + 0.5 - 128; v = np.arange(hh)[:, None] + 0.5 + np.zeros((1, hw))
V_FRONT, V_FULL, V_POINT = 700.0, 430.0, 105.0          # brow edge / panel full width from here forward / back point
HALF = 44.0                                              # half width in texture px (~8 cm at 5.4 px/cm)
halfw = np.where(v >= V_FULL, HALF, HALF * np.clip((v - V_POINT) / (V_FULL - V_POINT), 0, 1) ** 0.85)
panel = (v <= V_FRONT) & (v >= V_POINT) & (np.abs(u) < halfw)
# feather marks: small 'W'-ish chevrons pointing to the front, brick-offset rows
CW, RH = 10.0, 13.0                                      # column spacing (u px), row spacing (v px)
row = np.floor((v - V_POINT) / RH); off = (row % 2) * CW / 2
cu = (np.mod(u + 128 + off, CW) - CW / 2) / (CW / 2)    # -1..1 across a cell
cv = (np.mod(v - V_POINT, RH)) / RH                      # 0..1 along a cell (toward the front)
arm = np.abs(cv - (0.25 + 0.45 * np.abs(cu))) < 0.16    # chevron arms (apex toward the back)
notch = (np.abs(cu) < 0.18) & (cv > 0.55)                # centre tick behind the apex
mark = (arm | notch) & (np.abs(cu) < 0.85)
R = panel & mark
o = np.zeros((hh, hw, 3), np.uint8); o[R, 0] = 255
Image.fromarray(o).save(sys.argv[1]); print('ok', R.mean().round(3))
