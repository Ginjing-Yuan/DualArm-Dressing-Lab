"""Paths are world coordinates (SI). R = wearer's right, A."""
from pathlib import Path
import numpy as np,sys,json,math
D=Path(__file__).resolve().parent;ROOT=D.parent
sys.path[:0]=[str(ROOT/'jacket_lab'),str(ROOT/'standing_lab')]
from tailor import pattern
def line(knots):
    t=np.array([k[0] for k in knots]);p=np.array([k[1:] for k in knots],float)
    a=np.diff(p,axis=0)/np.diff(t)[:,None]
    deriv=np.zeros_like(p)
    deriv[1:-1]=np.where(a[:-1]*a[1:]>0,2*a[:-1]*a[1:]/np.where(abs(a[:-1]+a[1:])<1e-10,1,a[:-1]+a[1:]),0)
    out=[]
    for i,dt in enumerate(np.diff(t)):
        u=np.arange(int(dt))[:,None]/dt;w=u*u*(3-2*u)
        out.append((1-w)*p[i]+w*p[i+1]+dt*u*(1-u)*((1-u)*deriv[i]-u*deriv[i+1]))
    return np.vstack([*out,p[-1:]])
base=[[16,141,-780,1515],[32,272,-774,1495],[49,359,-689,1405],[70,392,-596,1210],[103,407,-554,901],[120,397,-544,770],[142,388,-508,663],[176,365,-237,642]]
def model(cfg):
    v,f,uv,reg,t=pattern()
    i,j=cfg.get('grip',[1,2]);g=np.array([t[side+'_front'][i:i+2,j:j+2].ravel() for side in 'RL'])
    if 'cuff' in cfg:
        for side in 'RL':
            for k,row in enumerate(t[side+'_sleeve'][:,:-1]):
                w=max(0,min(1,(k-11)/8));w=w*w*(3-2*w)
                v[row,:2]+=(v[row,:2]-v[row,:2].mean(0))*w*cfg['cuff']
    start=v[g].mean(1)
    knots=cfg.get('keys',base)
    path=np.stack([line([[0,*((start[k]*1000)*[s,1,1])],*knots])*[s,1,1]*.001 for k,s in enumerate([-1,1])],axis=1)
    if 'track' in cfg:path=np.array(cfg['track'],float)
    n=len(path)
    return v,f,g,t,np.concatenate([path,path[-2::-1]]) if cfg.get('reverse',False) else path,n-1
def load(n):return json.loads((D/(n+'.json')).read_text(encoding='utf-8'))
if __name__=='__main__':
    n=sys.argv[-1];v,f,g,t,p,u=model(load(n));np.savez(D/(n+'_goal.npz'),track=p,g=g,turn=u)
