"""Read every inner part of a built head package (as installed for name_id of `src_name`)."""
import sys, struct, tempfile
from pathlib import Path
sys.path[:0] = ['.', '../tc/apf_stadium_toolchain/tools']
import apf_pkg_build as B, apf_outer, apf_inner
def parts(pkgfile, index, src_name):
    pkg = open(pkgfile, 'rb').read()
    e, _, _, _ = B.read_source(index, src_name)
    td = Path(tempfile.mkdtemp()); align = 2048
    head = struct.pack('>6I', apf_outer.MAGIC, align, 1, 0, 1, 0); nm = '0A'.encode('utf-16-be').ljust(8, b'\0')
    start = (len(head) + 28 + align - 1) // align
    blob = head + struct.pack('>II8s', start + len(pkg) // align, 0, nm) + struct.pack('>III', e.name_id, start, len(pkg) // align)
    (td / '0A').write_bytes(blob.ljust(start * align, b'\0') + pkg)
    arc = apf_outer.parse_archive(td / '0A'); out = {}
    with apf_inner.ArchiveReader(arc) as rd:
        rec = apf_inner.parse_iff(rd, arc.entries[0], strict_footer=True); bl = {}
        for f in rec.files:
            for k, p in enumerate(f.parts):
                if p.block_index not in bl: bl[p.block_index] = apf_inner.decode_block(rd, rec, p.block_index, 1 << 30)
                out[(f.name, f.type_name, k)] = bl[p.block_index][p.offset:p.offset + p.length]
    return out
