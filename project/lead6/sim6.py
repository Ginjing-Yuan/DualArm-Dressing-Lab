"""Forward cloth search, dimensions per subject. SI units except explicitly mm."""
from pathlib import Path
import sys,os
L=Path(__file__).resolve().parent
sys.path.insert(0,str(L.parent/'sweep'))
from search import *
from stereo import StereoRig
from multiprocessing import get_context
import itertools
CODES='ABCDEF'
LEFT=np.arange(2)
def person(c):
    return loadpose(c+'2')
def rig(b,tri):
    s=StereoRig(view='front',origin=(0.,-1.15,2.),target=(0.,-.55,.855),baseline=.12,sigma_px=.25,seed=11,cloth_tri=tri)
    s._human=[(s._screen(b['v'],eye),*s._human[eye][1:]) for eye in range(2)]
    return s
def stem(c,r):return L/('start_'+c+str(r)+'.npz')
def patch_rot(f,yaw):
    f.cfg['yaw']=yaw
    f.off=f.v[f.g]-f.v[f.g].mean(1,keepdims=True)
    return f.rotated()
def basepath(c,row,g,ang=137):
    base=np.load(P/(c+'2Lb.npz'))['track'];t=np.arange(len(base)); tr=base.copy()
    tr+=(g-tr[0])*(1-smooth(t/19))[:,None,None]
    amp=smooth(t/19)*(1-smooth((t-18)/31))
    adv=smooth((t-18)/31)*(1-smooth((t-81)/53))
    tr[:,:,0]+=(amp*(840*.5-414.25)+adv*((840-828)*.14))[:,None]*signs*.001
    tr[:,:,1]-=adv[:,None]*30*.001
    tr[:,:,2]+=adv[:,None]*((9-row)*12-15)*.001
    tr[:,:,2]+=(1-smooth((t-156)/36))[:,None]*smooth((t-82)/55)[:,None]*(9-row)*.010
    yaw=127.+(ang-127.)*smooth(t/18)*(1-smooth((t-85)/48))
    return np.concatenate([np.repeat(tr[:1],32,axis=0),tr]),np.r_[127+(ang-127)*smooth(np.arange(32)/32),np.full(18,ang),yaw[18:]]
def deform(c,r):
    f=custom(np.load(P/(c+'L_cut.npy')),r);subject_setup(f,person(c))
    return f
def start(cr):
    c,r=cr
    f=deform(c,r)
    a=np.load(P/(c+'L_ready.npz'))
    p=a['p'];p[:,1]+=.101;p[:,2]+=subject(c)['dz_mm']*.001
    f.resume(p,a['vel']);tr,yaw=basepath(c,r,f.tcp)
    rot=morph(f.p[f.g]-f.tcp[:,None],patch_rot(f,137))
    V=[f.p.copy()];micro=[f.p[None].copy()]
    for i in range(1,77):
        f.step(tr[i],rot(smooth(i/32)) if i<32 else patch_rot(f,yaw[i]))
        V.append(f.p.copy());micro.append(f.subframes.copy())
    pos,vel=f.snapshot()
    np.savez(stem(c,r),p=pos,vel=vel,track=tr,yaw=yaw,v=V,steps=np.concatenate(micro))
    print('ready',c,r,round(strain(f)*100,2),np.round(tr[76]*1000).astype(int).tolist(),flush=True)
    if c=='F' and r==8:print('original matched',np.array_equal(pos,np.load(S/'continue.npz')['p']),flush=True)
def pool(fn,items,workers):
    with get_context('spawn').Pool(workers) as pl:
        for a in pl.imap_unordered(fn,items):
            if a is not None:print(a,flush=True)
if __name__=='__main__':
    pool(start,[(c,int(r)) for r in sys.argv[1:] for c in 'FABCDE'],6)
