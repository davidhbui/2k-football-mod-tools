import sys, os, numpy as np
sys.path[:0]=['.','player_tools','../tc/apf_stadium_toolchain/tools','../tc/apf_stadium_toolchain']
sys.path.append(os.path.expanduser('~/w/gs160'))
import render_cmp as RC
from PIL import Image, ImageDraw, ImageFont
E=os.path.expanduser; a_g,a_h,a_n,b_g,b_h,b_n,out=sys.argv[1:8]
A=RC.load(a_g,a_h,0x2002fc95); B=RC.load(b_g,b_h,0x2002fc95); Fa,Fb=RC.frame(A[0]),RC.frame(B[0])
C=Fb[0].mean(0); W=430; S=W*0.80/np.ptp(Fb[0][:,1])
V=[('side',-90,3),('front 3/4',-35,10),('back',180,18),('top',20,62)]
fnt=ImageFont.truetype('/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf',18)
can=Image.new('RGB',(W*4,(W+30)*2),(15,15,15)); d=ImageDraw.Draw(can)
for i,(nm,X,F) in enumerate(((a_n,A,Fa),(b_n,B,Fb))):
    for j,(vn,y,p) in enumerate(V):
        can.paste(RC.view(X[0],X[1],X[2],F,y,p,C,S,W),(W*j,30+i*(W+30))); d.text((W*j+6,6+i*(W+30)),f'{nm} - {vn}',fill=(255,220,90),font=fnt)
can.save(out); print('ok')
