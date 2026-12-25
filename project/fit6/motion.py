from pathlib import Path
import sys,json,os
P=Path(__file__).resolve().parent
sys.path.insert(0,str(P.parent/"batch18"))
from fabric import *
from route import line
def loadpose(name):
    return dict(np.load(P/(name+'_body.npz'))) if len(name)>1 else body(name)
def custom(v,row):
    f,_=material({**CFG,'solver':{**CFG['solver'],'grip':[row,0]}})
    f.v=v;f.coeff[:,0]=f.length(v)
    f.off=v[f.g]-v[f.g].mean(1,keepdims=True);f.off=f.rotated()
    return f
def pilot(b,key='L',row=5):
    f=custom(grade(key),row);subject_setup(f,b)
    dr=np.load(D/(key+'_drape.npz'))
    v=dr['p'].copy()
    v[:,1]+=.120
    f.resume(v,dr['vel']);f.off=dr['off'] if row==5 else f.off
    return f
def tips(b):
    hands=[b['v'][b[k]] for k in 'RL']
    return np.array([h[h[:,2].argmin()] for h in hands])
def make_track(f,x,y,z,mode=0):
    b=f.b;w=b['j'][:,2];sgn=np.array([-1,1])
    bottom=tips(b)[:,2]
    res=[]
    for j,s in enumerate(sgn):
        bx=1000*s*w[j,0]+x;by=1000*w[j,1]-y;bz=bottom[j]*1000+z
        X,Y,Z=1000*f.tcp[j]*[s,1,1]
        if mode==1:bz-=30
        ks=[[0,X,Y,Z],[20,X,-395,Z],[45,bx+10,by+105,bz-22],[65,bx,by,bz],[78,bx,by-8,bz+55],[101,bx,by+4,bz+211],[127,bx-13,by+16,bz+383]]
        res.append(line(ks)*[s,1,1])
    return np.stack(res,axis=1)*.001
def diag(f,frames):
    v=np.array(frames)
    m=tx.sleeve_metrics(v,f.b,f.t)
    tip=tips(f.b)
    arc=v[:,np.array([T[s+'_armscye'] for s in 'RL'])]
    rel=arc-tip[None,:,None,:]
    bottom=rel[np.arange(len(v))[:,None],np.arange(2)[None,:],np.argmin(rel[:,:,:,2],axis=2)]
    idx=np.abs(bottom[:,:,2]).argmin(0)
    print('entry vs tip',idx,np.round(1000*bottom[idx,range(2)]).astype(int).tolist(),'max & end',m['sleeve_count'].max(0),m['sleeve_count'][-1],flush=True)
    return m
def test(name,who,x,y,z,s='L',row=5):
    f=pilot(loadpose(who),s,int(row));tr=make_track(f,float(x),float(y),float(z))
    frames=[f.p.copy()];mx=0
    for i,p in enumerate(tr[1:],1):
        f.step(p,f.off);frames.append(f.p.copy())
        peak=(f.length(f.p)[:f.nmid]/f.coeff[:f.nmid,0]).max()
        mx=max(mx,peak)
        if i%15==0:f.debug(i)
        if peak>1.17:break
        if i==94 and not tx.sleeve_metrics(np.array(frames[-1:]),f.b,f.t)['armhole'].all():break
    print(name,round(mx,4));diag(f,frames)
    np.savez(P/(name+'.npz'),v=frames,track=tr[:len(frames)],rest=f.v,g=f.g,fps=f.fps,turn_tri=f.tri)
if __name__=='__main__':test(*sys.argv[1:])
