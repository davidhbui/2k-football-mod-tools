import struct
def mat_tex(d):
    u32=lambda o: struct.unpack_from('>I', d, o)[0]
    n=u32(0x20); t=0x24+u32(0x24)-1
    H={u32(t+i*0xE0):i for i in range(n)}
    mc=u32(0x30); mp=0x38+u32(0x38)-1
    out={}
    for m in range(mc):
        s=mp+m*0x28+0x20+u32(mp+m*0x28+0x20)-1
        e=mp+(m+1)*0x28+0x20+u32(mp+(m+1)*0x28+0x20)-1 if m+1<mc else s+0x400
        out[m]=[(H[u32(o)],o-s) for o in range(s,e,4) if u32(o) in H]
    return out
if __name__=='__main__':
    import sys
    for o in sys.argv[1:]:
        d=open(f'/mnt/user-data/uploads/APF Stadiums/Stadium Kit/scan/{o}/exterior.SCNE.part0.bin','rb').read()
        print(o, mat_tex(d))
