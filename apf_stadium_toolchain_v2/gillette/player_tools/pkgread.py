import sys, struct, tempfile
sys.path[:0]=['.','../tc/apf_stadium_toolchain/tools','../tc/apf_stadium_toolchain']
from pathlib import Path
import apf_pkg_build as B, apf_outer, apf_inner
def read(pkgfile, index, name, inner):
    pkg=open(pkgfile,'rb').read()
    e,rec0,_,_=B.read_source(index,name)
    with tempfile.TemporaryDirectory() as td:
        td=Path(td); align=2048
        head=struct.pack('>6I',apf_outer.MAGIC,align,1,0,1,0); nm='0A'.encode('utf-16-be').ljust(8,b'\0')
        start=(len(head)+28+align-1)//align
        blob=head+struct.pack('>II8s',start+len(pkg)//align,0,nm)+struct.pack('>III',e.name_id,start,len(pkg)//align)
        (td/'0A').write_bytes(blob.ljust(start*align,b'\0')+pkg)
        arc=apf_outer.parse_archive(td/'0A')
        with apf_inner.ArchiveReader(arc) as rd:
            rec=apf_inner.parse_iff(rd,arc.entries[0],strict_footer=True)
            f=[f for f in rec.files if f.name==inner and f.type_name=='SCNE'][0]; p=f.parts[0]
            return apf_inner.decode_block(rd,rec,p.block_index,1<<30)[p.offset:p.offset+p.length]
