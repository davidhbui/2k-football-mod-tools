"""Read a rebuilt package file (kit .pkg) back into (rec, blocks), same trick as apf_pkg_build.verify_package."""
import struct, tempfile, sys
from pathlib import Path
import apf_inner, apf_outer
def read_pkg(pkg: bytes, name_id: int):
    with tempfile.TemporaryDirectory() as td:
        td = Path(td); align = 2048
        head = struct.pack('>6I', apf_outer.MAGIC, align, 1, 0, 1, 0)
        name = '0A'.encode('utf-16-be').ljust(8, b'\0'); hdr_len = len(head) + 28
        start = (hdr_len + align - 1) // align; total = start + len(pkg) // align
        blob = head + struct.pack('>II8s', total, 0, name) + struct.pack('>III', name_id, start, len(pkg) // align)
        (td / '0A').write_bytes(blob.ljust(start * align, b'\0') + pkg)
        arc = apf_outer.parse_archive(td / '0A')
        with apf_inner.ArchiveReader(arc) as rd:
            rec = apf_inner.parse_iff(rd, arc.entries[0], strict_footer=True)
            blocks = [apf_inner.decode_block(rd, rec, i, 1 << 30) for i in range(len(rec.blocks))]
    return rec, blocks
def part(rec, blocks, name, typ, k):
    f = [x for x in rec.files if x.name == name and x.type_name == typ][0]; p = f.parts[k]
    return bytes(blocks[p.block_index][p.offset:p.offset + p.length])
