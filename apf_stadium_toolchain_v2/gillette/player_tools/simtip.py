"""Profile of the shoulder line after the game's pad tip (seesaw about |x| 20.5, tan 0.5 by pad weight)."""
import sys; sys.path[:0]=['.','../tc/apf_stadium_toolchain/tools']
import shoulder_reshape as SR, numpy as np
def prof(new, stock='/tmp/gs/player.scne'):
    d=open(stock,'rb').read(); n,m,s0,C,S,P,dr,idx=SR._mesh(d); t=SR._roles(P,dr)['torso']
    pf,_=SR.pad_fraction(d,P,dr)
    Q=SR._mesh(new)[5].copy(); ax=np.abs(Q[:,0]); Q[:,1]+=0.5*pf*(ax-20.5)*np.clip((P[:,1]-38)/6,0,1)
    xs,T=SR._profiles(Q,dr,idx,t); return xs,T
if __name__=='__main__':
    for f in sys.argv[1:]:
        xs,T=prof(open(f,'rb').read()); print(f.split('/')[-1]); print(' b',T['b'][8:66:4].round(1)); print(' f',T['f'][8:66:4].round(1))
