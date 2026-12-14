import sys, os, numpy as np
sys.path[:0]=['.','player_tools','../tc/apf_stadium_toolchain/tools','../tc/apf_stadium_toolchain']
sys.path.append(os.path.expanduser('~/w/gs160'))
import render_cmp as RC, f7_paint as FP
from PIL import Image
K=os.path.expanduser('~/mnt/Downloads/2k8Textures/Gillette GS159 - ESPN scorebug')
a=RC.load(K+'/gillette_sb1_global.pkg',K+'/f7pro_helmet_00.pkg',0x2002fc95)
b=RC.load(os.path.expanduser('~/w/gs160/gillette_sf14_global.pkg'),os.path.expanduser('~/w/tmpgs/helmpk/f7_uniform_helmet_00.iff.pkg'),0x2002fc95)
f=np.load(os.path.expanduser('~/w/tmpgs/like/f7feat.npz')); m=f['ok']&f['out']
for n,(sc,occ,nm) in (('GS159',a),('GS160',b)):
    x=nm[...,0]/127.5-1; y=nm[...,1]/127.5-1; s=np.hypot(x,y)[m]; o=occ[...,0][m]
    print(n,'normal tilt deg: mean %.2f p90 %.2f p99 %.2f | occ<200 %.3f  occ<120 %.4f'%(np.degrees(np.arcsin(np.clip(s,0,1))).mean(),np.degrees(np.arcsin(np.clip(np.percentile(s,90),0,1))),np.degrees(np.arcsin(np.clip(np.percentile(s,99),0,1))),(o<200).mean(),(o<120).mean()))
Pa=FP.shell(a[0],1)[0]; Pb=FP.shell(b[0],1)[0]; d=np.linalg.norm(Pa-Pb,axis=1)
print('shell move GS159->GS160 cm: mean %.3f p95 %.3f max %.3f; bbox a %s b %s'%(d.mean(),np.percentile(d,95),d.max(),np.ptp(Pa,0).round(2),np.ptp(Pb,0).round(2)))
# zoom crop of top-down
F=RC.frame(b[0]); C=F[0].mean(0); S=900*0.8/np.ptp(F[0][:,1])
for n,dd in (('159',a),('160',b)):
    im=RC.view(dd[0],dd[1],dd[2],RC.frame(dd[0]),20,62,C,S,W=900); im.crop((200,60,700,460)).save(os.path.expanduser(f'~/w/gs160/zoom_{n}.png'))
