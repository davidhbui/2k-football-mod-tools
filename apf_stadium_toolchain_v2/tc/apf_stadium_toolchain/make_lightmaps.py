"""Rebuild the stadium_aovis (day/afternoon/night) and night stadium_radiance block-1 parts with the cle_shade patch.

Usage: python3 make_lightmaps.py TAG   ->  cleveland_aovis_TAG_{day,afternoon,night}.bin, cleveland_radiance_TAG_night.bin
The patch values do not depend on the model (only the per-vertex UVs do), so these only change if cle_shade's
patch constants change.  Sources: the user's scan folder (outer_0472 / 0258 / 0800, pkg_0800_night)."""
import sys, os
sys.path.insert(0, 'tools'); sys.path.insert(0, '.')
import cle_shade
SCAN = os.environ.get('APF_SCAN', '/mnt/user-data/uploads/APF Stadiums/Stadium Kit/scan')
tag = sys.argv[1]
meta = open(f'{SCAN}/outer_0258/stadium_aovis.TXTR.part0.bin', 'rb').read()   # same 2048x1024 DXN layout in all three
for tod, o in (('day', 'outer_0472'), ('afternoon', 'outer_0258'), ('night', 'outer_0800')):
    raw = open(f'{SCAN}/{o}/stadium_aovis.TXTR.part1.bin', 'rb').read()
    open(f'cleveland_aovis_{tag}_{tod}.bin', 'wb').write(cle_shade.write_aovis_patch(meta, raw, night=(tod == 'night')))
raw = open(f'{SCAN}/pkg_0800_night/stadium_radiance.TXTR.part1.bin', 'rb').read()
open(f'cleveland_radiance_{tag}_night.bin', 'wb').write(cle_shade.write_night_radiance(raw))
print('ok')
