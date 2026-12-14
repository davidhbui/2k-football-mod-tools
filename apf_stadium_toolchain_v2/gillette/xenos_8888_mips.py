"""NB31: Xenos packed-mip addressing for 8_8_8_8 textures -- the 4_4_4_4 module (tools/apf_xenos_4444_mip_layout)
loaded as a second copy with 4 bytes per texel.  The 32x32-tile address extent is measured from the tiling
function itself rather than assumed."""
import importlib.util, sys
from pathlib import Path
T = Path(__file__).resolve().parents[2] / 'tools'
sys.path.insert(0, str(T))
spec = importlib.util.spec_from_file_location('apf_xenos_8888_mip_layout', T / 'apf_xenos_4444_mip_layout.py')
L = importlib.util.module_from_spec(spec); sys.modules[spec.name] = L; spec.loader.exec_module(L)
import apf_inner
L.BYTES_PER_BLOCK = 4; L.BYTES_PER_BLOCK_LOG2 = 2; L.FORMAT_4_4_4_4 = 6
L.TILE_ADDRESS_EXTENT_BYTES = max(apf_inner._tiled_2d_offset(x, y, 32, 2) for x in range(32) for y in range(32)) + 4
_orig = L.derive_layout
def derive_layout(md):
    md = dict(md); md['endianness'] = 1     # the shared checks only; endian swap is handled by the caller
    return _orig(md)
L.derive_layout_8888 = derive_layout
