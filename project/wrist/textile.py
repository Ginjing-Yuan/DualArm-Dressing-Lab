"""Repeat the soft3 gravity preparation with in-step tension limits."""
from simlift import *
def material(c):
    initial=json.loads((HERE/'soft3.json').read_text())
    f=Flow({**initial['cfg'],**c.get('solver',{}),'kernel':str(HOME/('twill' if c.get('adaptive') else 'weave' if 'warp' in c else 'woven'))})
    f.lib.configure(C.c_float(c['extension']),C.c_float(c['bias']),C.c_float(c.get('sor',1.65)),c.get('iters',90))
    if 'warp' in c:
        warp=set()
        for key,a in f.t.items():
            if a.ndim==2:
                warp.update(tuple(sorted(ab)) for ab in zip(a[:-1].ravel(),a[1:].ravel()))
        f.warp=np.array([tuple(ab) in warp for ab in f.e[:f.nmid]])
        f.limit=f32(1+np.r_[np.where(f.warp,c['warp'],c['extension']),np.full(len(f.f)*2,c['bias'])])
        f.lib.fabric(ptr(f.limit),len(f.limit))
    return f,initial['prep']
def inspect(f,i):
    r=f.length(f.p)/f.coeff[:,0]-1
    print('%3d: max %5.2f P99 %5.2f bias %5.2f caps'%(i,100*r[:f.nmid].max(),100*np.percentile(r[:f.nmid],99),100*r[f.nmid:f.nmid+len(f.f)*2].max()),mm(f.p[f.sh]).ravel(),flush=True)
def load_drape(name):
    c=json.loads((HOME/(name+'.json')).read_text())
    f,_=material(c)
    a=np.load(HOME/(c.get('source',name)+'_drape.npz'))
    f.off=a['off'];f.resume(a['p'],a['vel'])
    return f
def run(n):
    cfg=json.loads((HOME/(n+'.json')).read_text())
    f,prep=material(cfg)
    if cfg.get('relax'):
        # Keep the already grasped, verified resting shape as a warm start.
        a=np.load(HERE/'soft3.npz')
        f.resume(a['p'],a['vel'])
        f.off=a['off'];first=f.tcp.copy()
        n0=cfg.get('ramp',20);tau=cfg['relax']
        history=[f.p.copy()]
        for j in range(tau):
            lim=f32(f.limit+(1-smooth(min((j+1)/n0,1.)))*.32)
            f.lib.fabric(ptr(lim),len(lim))
            f.step(first,f.off)
            history.extend(f.subframes.copy())
            if j%10==9:inspect(f,-tau+j)
        pos,vel=f.snapshot()
        np.savez(HOME/(n+'_drape.npz'),p=pos,vel=vel,off=f.off)
        np.save(HOME/(n+'_warm.npy'),np.asarray(history))
        if cfg.get('closed',False):return
    else:f.prep(str(HOME/(n+'_drape')),**{**prep,**cfg.get('prep',{})})
    # initialize simulation from last equilibrium state
    f.off=np.load(HOME/(n+'_drape.npz'))['off']
    inspect(f,0)
    a=json.loads((HOME/'pilot0.json').read_text())
    path=trajectory(f.tcp,a['keys'])
    if not cfg.get('prep'):path=np.load(HOME/'pilot0.npz')['track']
    frames=[f.p.copy()];stages=['align']
    for i,p in enumerate(path[1:],1):
        f.step(p,f.off)
        frames.append(f.p.copy());stages.append('align' if i<=66 else 'probe' if i<=84 else 'lift')
        if i%10==0 or i in [66,78,81,84,199]:inspect(f,i)
        if i==cfg.get('until',199):break
    output(n+'_free',f,frames,path[:len(frames)],stages)
if __name__=='__main__':run(sys.argv[-1])
