import subprocess, sys
d=open('/tmp/xex/image.bin','rb').read()
base=0x82000000
def dis(a0,a1):
    b=d[a0-base:a1-base]
    txt=' '.join('0x%02x'%x for x in b)
    r=subprocess.run(['llvm-mc-18','--disassemble','-triple=powerpc-unknown-unknown','-mcpu=pwr7'],input=txt,capture_output=True,text=True)
    lines=[l for l in r.stdout.splitlines() if l.strip() and not l.strip().startswith('.text')]
    out=[]
    a=a0
    for l in lines:
        out.append(f'{a:08x}  {l.strip()}'); a+=4
    return out
if __name__=='__main__':
    a0=int(sys.argv[1],16); a1=int(sys.argv[2],16)
    print('\n'.join(dis(a0,a1)))
