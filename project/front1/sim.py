"""Forward (no animation reversal) cloth trials, only two anterior grip patches driven.
Lengths in m, 90 Hz. Each process owns one native solver. Frame indices zero-based internally."""
from pathlib import Path
import sys
O=Path(__file__).resolve().parent
sys.path.insert(0,str(O.parent/'fit6'))
from motion import *
sys.path.insert(0,str(P))
import nero_fit
RINGS=np.stack([T[s+'_armscye'] for s in 'RL'])
HIGH,WAIT,START=72,12,168
DZ=.400
def init(code):
    b=loadpose(code+'2')
    f=custom(np.load(P/(code+'L_cut.npy')),9)
    subject_setup(f,b)
    d=np.load(P/(code+'L_ready.npz'))
    p=d['p'];p[:,1]+=.101;p[:,2]+=subject(code)['dz_mm']*.001
    f.resume(p,d['vel'])
    return f

def movement(code,mode):
    base=code+'2Lb'
    a=np.load(P/(base+'.npz'));ref=a['track']
    q=np.load(P/(base+'_q.npy'))
    t=np.arange(START)
    h=DZ*(smooth(t/HIGH)-smooth((t-HIGH-WAIT)/HIGH))
    up=ref[0][None]+h[:,None,None]*[0.,0.,1.]
    uq=q[0][None]+h[:,None,None]*np.array([0.,1000.]+[0.]*7)
    delay=0 if mode=='S' else int(mode[1:])
    t=np.arange(len(ref)+delay)
    j=np.minimum(t,len(ref)-1)
    late=np.where(t<=44,t,np.maximum(44,t-delay))
    ix=np.stack((j,late) if mode[0]=='R' else (late,j),axis=1)
    track=np.concatenate((up,ref[ix,np.arange(2)]))
    qq=np.concatenate((uq,q[ix,np.arange(2)]))
    return track,qq,ix

def first(mask):
    return next((int(i) for i in np.flatnonzero(mask)),-1)
def save(name,f,track,q,V,dist,strain,reason,ix):
    V=np.asarray(V);n=len(V);b=f.b
    m=tx.sleeve_metrics(V,b,T)
    c=tx.coverage(V[-20:],f.tri,b)
    ok=bool(n==len(track) and m['threaded'][-20:].all() and (c==9).all())
    enter=first(m['armhole'].all(1))
    contact=first(np.array(dist)<=.007)
    d=dict(name=name,body=name[:2],pattern=name[0]+'L',row=9,frames=n,stop=reason,peak=round(100*(max(strain)-1),3),
       count=m['sleeve_count'][-1].tolist(),coverage=c[-1].tolist(),hold_min=c.min(0).tolist(),entry=enter+1,
       first_sides=[first(s)+1 for s in m['armhole'].T],thread=first(m['threaded'].all(1))+1,success=ok,
       approach=START+1,contact=contact+1,early_contact=bool(0<=contact<=START))
    np.savez(O/(name+'_diag.npz'),count=m['sleeve_count'],threaded=m['threaded'],armhole=m['armhole'],dist=dist,strain=strain)
    np.savez(O/(name+'.npz'),v=V,track=track[:n],turn_tri=f.tri,g=f.g,rest=f.v,fps=f.fps,tips=tips(b),high=HIGH,start=START,contact=contact,ix=ix[:n-START])
    np.save(O/(name+'_q.npy'),q[:n])
    (O/(name+'_result.json')).write_text(json.dumps(d,ensure_ascii=False),encoding='utf8')
    print(d,flush=True)
def sim(name):
    code=name[0];mode=name[2:]
    track,q,ix=movement(code,mode)
    f=init(code)
    assert np.max(abs(f.tcp-track[0]))<1e-6
    if mode=='S':
        frames=[f.p.copy()];dist=[float(f.dist(f.p).min())];strain=[1.]
    else:
        a=np.load(O/(name[:2]+'_prefix.npz'))
        frames=list(a['frames']);dist=list(a['dist']);strain=list(a['strain'])
        f.resume(a['p'],a['vel'])
        assert np.array_equal(f.p,frames[-1])
    reason='完成路径'
    for i in range(len(frames),len(track)):
        f.step(track[i],f.off)
        frames.append(f.p.copy())
        dist.append(float(f.dist(f.p).min()))
        strain.append(float((f.length(f.p)[:f.nmid]/f.coeff[:f.nmid,0]).max()))
        if i in (HIGH,START) or i%60==0:
            print(i, np.round((f.p[RINGS][:,:,2].min(1)-tips(f.b)[:,2])*1000),round(1000*min(dist),2),round(max(strain),4),flush=True)
        if i==START+44 and mode=='S':
            p,vel=f.snapshot();np.savez(O/(name[:2]+'_prefix.npz'),p=p,vel=vel,frames=frames,dist=dist,strain=strain)
        if strain[-1]>1.125:
            reason='过伸';break
        if i>=START and ix[i-START].min() in (106,132,165,205):
            if not tx.sleeve_metrics(f.p[None],f.b,T)['armhole'].all():
                reason='双侧未同时入袖';break
    save(name,f,track,q,frames,dist,strain,reason,ix)
if __name__=='__main__':sim(sys.argv[1])
