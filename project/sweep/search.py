"""Bilateral placket grid search. Coarse tests use fewer numerical substeps only."""
from pathlib import Path
import sys,os,time,json,csv
S=Path(__file__).resolve().parent
sys.path.insert(0,str(S.parent/'midgrip'))
from common import *
import cv2
cv2.setNumThreads(1)
v0=np.load(P/'FL_cut.npy')
D0=dict(np.load(P/'FL_ready.npz'))
b=loadpose('F2')
tip=tips(b)
signs=np.array([-1.,1.])
def crot(f,yaw):
    f.cfg['yaw']=yaw
    f.off=v0[f.g]-v0[f.g].mean(1,keepdims=True)
    return f.rotated()
def setup(f,r,body=False):
    if body:subject_setup(f,b)
    p=D0['p'].copy();p[:,1]+=.101;p[:,2]+=subject('F')['dz_mm']*.001
    f.resume(p,D0['vel']);set_grip(f,patch([r,r]))
    if not body:
        f.lib.sdf(ptr(f32(np.zeros((3,3)))),ptr(i32(np.zeros((1,3)))),0)
    return f
def morph(u,w):
    def basis(a):
        x=a[:,1]-a[:,0];x=x/np.linalg.norm(x,axis=1,keepdims=True)
        z=np.cross(x,a[:,2]-a[:,0]);z=z/np.linalg.norm(z,axis=1,keepdims=True)
        return np.stack([x,np.cross(z,x),z],axis=1)
    a=basis(u);b1=basis(w);start=u@a.transpose(0,2,1);end=w@b1.transpose(0,2,1)
    rot=[cv2.Rodrigues(q.T@k)[0] for q,k in zip(a,b1)]
    def fn(t):return ((1-t)*start+t*end)@a@np.stack([cv2.Rodrigues(t*r)[0] for r in rot])
    return fn
def shape(r):
    # Sum of oriented area, not a convex hull. Oppositely wound folds cancel.
    r=r.astype(float)*1000
    x,y,z=(r-r.mean(-2,keepdims=True)).transpose(2,0,1)
    area=.5*np.abs(np.sum(x*np.roll(y,-1,axis=-1)-y*np.roll(x,-1,axis=-1),axis=-1))
    return np.ptp(z,axis=-1),area
def disk(r):
    u=r[:,:2]*1000
    # Ignore one-pixel boundary; original order preserves indentations.
    q=np.round(u-u.min(0)+4).astype(np.int32)
    mask=np.zeros(tuple((q.max(0)+5)[::-1]),np.uint8)
    cv2.fillPoly(mask,[q],1)
    return max(0.,2*float(cv2.distanceTransform(mask,cv2.DIST_L2,5).max())-2)
def metrics(rings):
    spans,areas=shape(rings)
    diam=np.array([disk(r) for r in rings])
    return np.array([*spans,*areas/100.,*diam])
def score(m):
    # The worse side drives the ranking. Larger projected area and in-circle,
    # smaller vertical excursion. No assumption of successful threading.
    return min(m[2:4])**.5*min(m[4:6])/(60+max(m[:2]))
def runpoint(args):
    global simf
    r,width,yaw,full=args
    if 'simf' not in globals():
        simf=custom(v0,9)
    f=setup(simf,r)
    f.sub=6 if full else 2;f.it=11 if full else 6
    f.args=[C.c_float(q) for q in [1/(90*f.sub),.992**(6/f.sub),f.cfg['friction'],9.81]]
    p0=f.tcp.copy();c=np.tile(p0.mean(0),(2,1));c[:,0]=signs*width*.0005
    target=crot(f,yaw);rot=morph(f.p[f.g]-p0[:,None],target)
    peak=0;frames=[]
    for k in range(1,63):
        t=smooth(k/30)
        f.step(p0+t*(c-p0),rot(t) if k<30 else target)
        if k%3==0 or full:peak=max(peak,strain(f))
        if peak>.145 or not np.isfinite(f.p).all():break
        if k>52:frames.append(metrics(f.p[RINGS]))
    z=np.mean(frames,0) if len(frames)==10 else np.zeros(6)
    result=dict(row=r,width=width,yaw=yaw,full=full,peak=100*peak,n=k,score=score(z) if peak<=.125 and k==62 else 0.,
        spanR=z[0],spanL=z[1],areaR=z[2],areaL=z[3],diamR=z[4],diamL=z[5])
    return result
def launch(items,label,workers=5):
    from multiprocessing import get_context
    t=time.time()
    with get_context('spawn').Pool(workers) as pool,(S/(label+'.csv')).open('w',encoding='utf8',newline='') as fp:
        for n,d in enumerate(pool.imap_unordered(runpoint,items),1):
            if n==1:
                cw=csv.DictWriter(fp,fieldnames=list(d));cw.writeheader()
            cw.writerow(d);fp.flush()
            print(n,round(time.time()-t,1),d['row'],d['width'],d['yaw'],round(d['score'],2),round(d['peak'],2),flush=True)
def grid():
    rows=[9,10,8,11,7,6,12,13,14,15,16,18,21,23,26,29,32,35]
    rows+=sorted(set(range(36))-set(rows))
    return [(r,w,a,0) for w,a in [(828,127),(750,97),(885,157)] for r in rows]
if __name__=='__main__':launch(grid(),'grid')
