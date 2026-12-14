"""SF69 (user: still see-through seats, "check the seat texture"): Metro's seat cushion texture 42 (128 x 128,
format 8_8 = alpha + luminance per texel, used only by the seat materials 59 / 62 / 75) is cut out around each
seat: rounded corners and the edges between the seats are alpha 0.  In Metro the concrete is drawn before the
seats, so whatever shows through the cut-outs is concrete.  In Soldier the seating slope is material 73, whose
only draws are in foodcourt001 -- drawn AFTER the four seat nodes -- so the slope behind the cut-outs is rejected
by the seats' depth and the background (the Chicago ground, drawn first without depth test) shows through:
the green between the seats.

Fix: make texture 42 opaque.  Every texel (base + all mips, incl. the packed tail) gets alpha 255, and its
luminance is blended toward a dark shadow value by how transparent it was, so the cut-outs read as the shadowed
gaps between the seats (tinted per material like the seat itself).  Bytes are edited in place (each texel is an
independent 2-byte pair, so tiling does not matter): even byte = alpha, odd byte = luminance (8in16 endianness).
"""
import numpy as np
import tex_patch

SEAT_TEX = 42
GAP_LUM = 38          # shadow between the seats, before the seat tint (cushion texels are ~150-240)


def patch(block1, scne0):
    meta, base_at, mip_at = tex_patch.texture_slot(scne0, SEAT_TEX)
    assert int(meta['format']) == 10 and int(meta['endianness']) == 1, meta
    out = bytearray(block1)
    for at, n in ((base_at, int(meta['vc_base_data_length'])), (mip_at, int(meta['vc_mip_data_length']))):
        px = np.frombuffer(bytes(out[at:at + n]), np.uint8).reshape(-1, 2).astype(float)
        a, l = px[:, 0] / 255.0, px[:, 1]
        px[:, 1] = np.round(l * a + GAP_LUM * (1 - a))
        px[:, 0] = 255
        out[at:at + n] = px.astype(np.uint8).tobytes()
    return bytes(out)
