import sys, numpy as np
sys.path[:0]=['.','../tc/apf_stadium_toolchain/tools','../tc/apf_stadium_toolchain']
import pkg_read as PR
from pathlib import Path
a=Path(sys.argv[1]).read_bytes(); b=Path(sys.argv[2]).read_bytes(); nid=int(sys.argv[3],16)
ra,ba=PR.read_pkg(a,nid); rb,bb=PR.read_pkg(b,nid)
n=0
for fa,fb in zip(ra.files,rb.files):
    for k,(pa,pb) in enumerate(zip(fa.parts,fb.parts)):
        da=bytes(ba[pa.block_index][pa.offset:pa.offset+pa.length]); db=bytes(bb[pb.block_index][pb.offset:pb.offset+pb.length])
        if da!=db:
            n+=1; x=np.frombuffer(da,np.uint8); y=np.frombuffer(db,np.uint8) if len(da)==len(db) else None
            print(fa.name,fa.type_name,k,len(da),len(db),'bytes diff', None if y is None else int((x!=y).sum()))
print('parts differing',n,'files',len(ra.files),len(rb.files))
