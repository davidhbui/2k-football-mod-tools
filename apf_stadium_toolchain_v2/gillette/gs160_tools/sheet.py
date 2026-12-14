import sys, os, numpy as np
sys.path[:0]=['.','player_tools','../tc/apf_stadium_toolchain/tools','../tc/apf_stadium_toolchain']
sys.path.append(os.path.expanduser('~/w/gs160'))
import render_cmp as RC
from PIL import Image, ImageDraw, ImageFont
E=os.path.expanduser; K=E('~/mnt/Downloads/2k8Textures/Gillette GS159 - ESPN scorebug'); R=E('~/mnt/2k-football-mod-tools/apf_stadium_toolchain_v2/gillette/checks/gs160_ref/')
a=RC.load(K+'/gillette_sb1_global.pkg',K+'/f7pro_helmet_00.pkg',0x2002fc95)
b=RC.load(E('~/w/gs160/gillette_sf14_global.pkg'),E('~/w/tmpgs/helmpk/f7_uniform_helmet_00.iff.pkg'),0x2002fc95)
Fa,Fb=RC.frame(a[0]),RC.frame(b[0]); C=Fb[0].mean(0)
fnt=ImageFont.truetype('/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf',20)
W=420; S=W*0.80/np.ptp(Fb[0][:,1])
sh1=Image.open(E('~/mnt/Downloads/Screenshot_20261025-145002.png')).convert('RGB').crop((440,40,1340,940)).resize((W,W),Image.LANCZOS)
sh2=Image.open(R+'Screenshot_20261025-144622.png').convert('RGB').crop((860,400,1060,600)).resize((W,W),Image.NEAREST)
# close-up: top-front-right like 145002 ; gameplay: from behind and above like 144622
ra1=RC.view(a[0],a[1],a[2],Fa,-35,60,C,S,W); rb1=RC.view(b[0],b[1],b[2],Fb,-35,60,C,S,W)
def game(d,F):
    im=RC.view(d[0],d[1],d[2],F,190,50,C,S,W); return im.resize((84,84),Image.LANCZOS).resize((W,W),Image.NEAREST)
ra2,rb2=game(a,Fa),game(b,Fb)
can=Image.new('RGB',(W*3,W*2+70),(18,18,18)); dr=ImageDraw.Draw(can)
for j,t in enumerate(['In game (SpeedFlex, GS15x, Oct 25)','GS159 F7 Pro (render)','GS160 F7 Pro SF14 (render)']): dr.text((j*W+8,6),t,fill=(240,240,240),font=fnt)
for j,im in enumerate([sh1,ra1,rb1]): can.paste(im,(j*W,34))
for j,im in enumerate([sh2,ra2,rb2]): can.paste(im,(j*W,34+W+36))
dr.text((8,W+40),'Gameplay camera size (helmet ~170 px in a 1080p frame; renders at matched pixel size, enlarged 5x)',fill=(200,200,200),font=fnt)
can.save(E('~/mnt/2k-football-mod-tools/apf_stadium_toolchain_v2/gillette/checks/GS160_vs_ingame.png')); print('ok')
