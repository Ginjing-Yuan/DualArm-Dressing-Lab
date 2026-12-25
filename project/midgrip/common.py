"""Reference jacket landmarks and the existing forward cloth solver. All positions in m."""
from pathlib import Path
import sys
M=Path(__file__).resolve().parent
sys.path.insert(0,str(M.parent/'front1'))
from sim import *
import time
front=np.stack([T[s+'_front'] for s in 'RL'])
pit=RINGS[:,16]
shoulders=np.stack([T[s+'_shoulder'] for s in 'RL'])
def patch(rows):
    return np.stack([front[j,r:r+2,:2].reshape(-1) for j,r in enumerate(rows)])
def centres(p):
    v=p[front[:,:,:2]].mean(2)
    return (v[:,:-1]+v[:,1:])*.5
def choose(p):
    diff=(centres(p)[:,:,2]-p[pit,2,None])
    ix=np.abs(diff).argmin(1)
    return ix,diff[np.arange(2),ix]*1000
def set_grip(f,g):
    pos,vel=f.snapshot()
    f.g=g.copy()
    f.grip=i32(f.g.ravel())
    c=f.cfg;v=f32(f.v)
    f.lib.init(ptr(v),len(v),ptr(f.grip),len(f.grip),C.c_float(c['wall']),C.c_float(c['thick']),C.c_float(c['search']))
    f.resume(pos,vel)
    assert np.array_equal(f.p,pos)
def strain(f):
    return float((f.length(f.p)[:f.nmid]/f.coeff[:f.nmid,0]).max()-1)
def hanger(code):
    v=np.load(P/(code+'L_cut.npy'))
    f=custom(v,10)
    dummy=f32(np.zeros((3,3)));faces=i32(np.zeros((1,3)));f.lib.sdf(ptr(dummy),ptr(faces),0)
    f.resume(v,np.zeros_like(v));set_grip(f,shoulders)
    pin=f.p[shoulders].copy();g=pin.mean(1)
    hist=[]
    for i in range(180):
        f.step(g,pin-g[:,None])
        hist.append(f.p.copy())
        if i%30==29:
            print('hanging',i+1,choose(f.p),'dz from earlier mm',round(float(1000*abs(hist[-1][pit,2]-hist[-20][pit,2]).max()),2),flush=True)
            if i>=89 and abs(hist[-1][pit,2]-hist[-20][pit,2]).max()<.001:break
    p,vel=f.snapshot()
    rows,diff=choose(p)
    np.savez(M/(code+'_hanger.npz'),p=p,vel=vel,rows=rows,diff=diff,history=hist)
if __name__=='__main__':hanger(sys.argv[1])
