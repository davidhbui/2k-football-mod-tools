"""Gillette Stadium in the stadium-toolchain frame (metres, Y up, field centre at origin, +z = north end
(lighthouse / video-board end), +x = west sideline).  Source geometry: OpenStreetMap (data/osm_gillette.json).

STADIUM_AZ = true azimuth of the model's +z, fitted from the OSM pitch polygon (minimum-area rectangle) and
checked against the lighthouse, which stands on the axis behind the north end zone.  Confirm with an aerial or a
compass shot before the first lit build (README section 6, shadow rule 1).
"""
import json, os, math
import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
OSM = json.load(open(os.path.join(HERE, 'data', 'osm_gillette.json')))
LAT0 = 42.0909
KX = math.cos(math.radians(LAT0)) * 111320.0     # m per degree lon
KY = 110574.0                                      # m per degree lat


def en(lonlat):
    a = np.asarray(lonlat, float)
    return np.c_[(a[:, 0] + 71.2643) * KX, (a[:, 1] - LAT0) * KY]   # (east, north) metres


def fit_pitch():
    P = en(OSM['pitch'])
    c = P.mean(0)
    best = None
    for a in np.arange(0, 180, 0.05):
        t = math.radians(a)
        u = np.array([math.sin(t), math.cos(t)])          # along-axis unit (east, north)
        v = np.array([u[1], -u[0]])
        s, q = (P - c) @ u, (P - c) @ v
        area = np.ptp(s) * np.ptp(q)
        if best is None or area < best[0]:
            best = (area, a, (s.max() + s.min()) / 2, (q.max() + q.min()) / 2, np.ptp(s), np.ptp(q))
    area, a, ds, dq, L, W = best
    t = math.radians(a)
    u = np.array([math.sin(t), math.cos(t)]); v = np.array([u[1], -u[0]])
    centre = c + ds * u + dq * v
    # +z must point to the lighthouse end
    lh = en(OSM['lighthouse']).mean(0)
    if (lh - centre) @ u < 0:
        a = (a + 180) % 360
    return centre, a, L, W


CENTRE_EN, AZ_TRUE, PITCH_L, PITCH_W = fit_pitch()
STADIUM_AZ = AZ_TRUE if AZ_TRUE <= 180 else AZ_TRUE - 360       # true azimuth of +z, degrees (negative = west of north)


def to_model(lonlat):
    """lon/lat -> (x, z) metres in the model frame (+z north end, +x west sideline)."""
    d = en(lonlat) - CENTRE_EN
    t = math.radians(AZ_TRUE)
    zhat = np.array([math.sin(t), math.cos(t)])                  # (east, north) of +z
    xhat = np.array([-math.cos(t), math.sin(t)])                 # +z turned 90 deg anticlockwise = west-ish
    return np.c_[d @ xhat, d @ zhat]


if __name__ == '__main__':
    print(f'STADIUM_AZ = {STADIUM_AZ:.2f} deg (true azimuth of +z); pitch polygon {PITCH_L:.1f} x {PITCH_W:.1f} m')
    lh = to_model(OSM['lighthouse']).mean(0)
    print(f'lighthouse centre: x {lh[0]:.1f}  z {lh[1]:.1f} m')
    S = to_model(OSM['stadium_outer'])
    print(f'stadium outline: x {S[:,0].min():.0f}..{S[:,0].max():.0f}  z {S[:,1].min():.0f}..{S[:,1].max():.0f} m')
