from route import *
import ctypes as C, time,sys
def f32(x):return np.ascontiguousarray(x,dtype=np.float32)
def i32(x):return np.ascontiguousarray(x,dtype=np.int32)
def ptr(a):return C.c_void_p(a.ctypes.data)
class Engine:
 def __init__(self,cfg):
    self.lib=C.CDLL(str(D/(cfg.get('kernel','kernel')+'.dll')))
    self.b=dict(np.load(ROOT/'standing_lab/patient.npz'))
    v=f32(self.b['v']);tri=i32(self.b['tri'])
    self.lib.sdf(ptr(v),ptr(tri),len(tri))
    if cfg.get('hull',False):
        a=np.arange(168);z=(a+.5)/84-1;theta=a*np.pi*(np.sqrt(5)-1)
        dirs=f32(np.column_stack([np.cos(theta)*np.sqrt(1-z*z),np.sin(theta)*np.sqrt(1-z*z),z]))
        for side in 'RL':
            points=f32(v[self.b[side]]);bounds=f32((points@dirs.T).max(0))
            self.lib.hull(ptr(dirs),ptr(bounds),len(dirs),ptr(points),len(points))
 def start(self,cfg):
    v,f,g,t,path,u=model(cfg); self.v=v;self.f=f;self.g=g;self.t=t
    # Alternate diagonals for collision mesh. Constrain both diagonals for membrane shear.
    tri=f[:,[[0,1,2],[0,2,3]]].reshape(-1,3)
    edge=np.unique(np.sort(np.column_stack([f.ravel(),np.roll(f,1,axis=1).ravel()]),axis=1),axis=0)
    diag=np.concatenate([f[:,[0,2]],f[:,[1,3]]])
    self.original=edge;self.nmid=len(edge)
    weights=[np.full(len(edge),cfg.get('mem',.96)),np.full(len(diag),cfg.get('shear',.35))]
    hinges=[]
    for name,q in t.items():
        if q.ndim!=2:continue
        for grid in [q,q.T]:
            hinges.append(np.column_stack([grid[:-2].ravel(),grid[2:].ravel()]))
    hinges=np.concatenate(hinges)
    weights.append(np.full(len(hinges),cfg.get('bend',.06)))
    spans=[]
    for k in ('R','L'):
        for q in (t[k+'_front'],t[k+'_back'],t[k+'_sleeve']):
            for A in [q,q.T]:spans.append(np.column_stack([A[:-4].ravel(),A[4:].ravel()]))
    span=np.concatenate(spans);weights.append(np.full(len(span),cfg.get('long',.007)))
    self.e=i32(np.vstack([edge,diag,hinges,span]))
    self.coeff=f32(np.column_stack([self.length(v),np.concatenate(weights)]))
    self.tri=i32(tri)
    self.grip=i32(g.ravel())
    self.off=v[g]-v[g].mean(1,keepdims=True)
    rest=f32(v)
    self.lib.init(ptr(rest),len(v),ptr(self.grip),len(self.grip),C.c_float(cfg.get('wall',.0055)),C.c_float(cfg.get('thick',.0035)),C.c_float(cfg.get('search',.004)))
    return path,u
 def length(self,v):return np.linalg.norm(v[self.e[:,0]]-v[self.e[:,1]],axis=1)
 def solve(self,n,cfg):
    now=time.perf_counter()
    track,u=self.start(cfg)
    fps=cfg.get('fps',24); frames=[f32(self.v)]
    capture=cfg.get('capture',False)
    if capture:
        sub=cfg.get('sub',6)
        out=np.lib.format.open_memmap(D/(n+'_steps.npy'),mode='w+',dtype='f',shape=((len(track)-1)*sub+1,len(self.v),3))
        out[0]=self.v
    for i in range(1,len(track)):
        target=f32(track[i,:,None,:]+self.off)
        sub=cfg.get('sub',6);it=cfg.get('it',9)
        dt=1./(fps*sub)
        settings=[dt,cfg.get('damp',.975),cfg.get('friction',.08),cfg.get('gravity',9.81)]
        p=np.empty_like(frames[0])
        if capture:self.lib.capture(ptr(out[1+(i-1)*sub]))
        self.lib.step(ptr(p),len(p),ptr(self.tri),len(self.tri),ptr(self.e),len(self.e),self.nmid+(len(self.f) if cfg.get('diag',True) else 0),ptr(self.coeff),ptr(self.grip),len(self.grip),ptr(target),sub,it,*map(C.c_float,settings))
        frames.append(p)
        if i%15==0 or i==u or i==len(track)-1:
            ratio=self.length(p)[:self.nmid]/self.coeff[:self.nmid,0]
            t=self.t
            print('%d t%.1f edge %.2f %.2f'%(i,time.perf_counter()-now,ratio.max(),np.percentile(ratio,99)),'cap pit cuff neck',np.round(1000*p[[t['R_armscye'][0],t['R_armscye'][16],t['R_cuff'][0],0]]).astype(int).ravel(),flush=True)
            if ratio.max()>4:break
    np.savez(D/(n+'.npz'),v=frames,track=track[:len(frames)],turn=u,g=self.g,rest=self.v,fps=fps,turn_tri=self.tri)
if __name__=='__main__':
 cfgs=sys.argv[1:];engine=Engine(load(cfgs[0]))
 for n in cfgs:engine.solve(n,load(n))
