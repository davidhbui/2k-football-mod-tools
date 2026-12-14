import sys,struct
sys.path.insert(0,'/home/claude/tc/apf_stadium_toolchain'); sys.path.insert(0,'/home/claude/tc/apf_stadium_toolchain/tools')
import apf_inner, extmat
from PIL import Image
S='/mnt/user-data/uploads/APF Stadiums/Stadium Kit/scan/outer_0248/'
s0=open(S+'stadium.SCNE.part0.bin','rb').read(); b1=open(S+'stadium.SCNE.part1.bin','rb').read()
u32=lambda o: struct.unpack_from('>I',s0,o)[0]
n=u32(0x20); t=0x24+u32(0x24)-1
MT=extmat.mat_tex(s0)
for m in (14,16,19,39,43,46,48,49,56,58,59,61,62,73): print('mat',m,MT.get(m))
info=[]
for i in range(n):
    raw=s0[t+i*0xE0:t+i*0xE0+0xE0]
    try:
        meta=dict(apf_inner.parse_txtr_metadata(raw))
        at=u32(t+i*0xE0+0x6C)&~0xFFF
        L=meta['vc_base_data_length']
        mm=dict(meta)
        W,H,rgba=apf_inner.decode_txtr_base_rgba(mm,b1[at:at+L])
        im=Image.frombytes('RGBA',(W,H),rgba); im.save(f'/home/claude/d248/tex/t{i:02d}.png')
        info.append((i,meta['format'],W,H))
    except Exception as e:
        info.append((i,'ERR',str(e)[:60]))
for x in info: print(x)
