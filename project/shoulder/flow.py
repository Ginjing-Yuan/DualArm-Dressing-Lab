"""Forward jacket simulation. Grips are the only driven cloth vertices."""
from pathlib import Path
import sys,time
HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE.parent/'roundtrip'))
from solve import *
cfg0=dict(grip=[2,2],cuff=.21,gravity=9.81,sub=6,it=11,bend=.13,long=.017,kernel=str(HERE/'fabric_step'),friction=.053,damp=.977,wall=.0065,thick=.0048,search=.004,hull=True,fps=90)
sign=np.array([-1.,1.])
def pair(x,y,z):return np.column_stack([sign*x,np.broadcast_to(y,(2,)),np.broadcast_to(z,(2,))])
def mm(p):return np.round(1000*np.array(p)).astype(int)
def smooth(t):return t*t*(3.-2.*t)
class Flow(Engine):
 def __init__(self,cfg={}):
    self.cfg=c={**cfg0,**cfg};super().__init__(c);self.start(c)
    self.seam=np.array([self.t[k+'_shoulder'] for k in 'RL'])
    self.sh=self.seam[:,-1];self.pit=np.array([self.t[k+'_armscye'][16] for k in 'RL'])
    self.tips=np.array([self.b['v'][self.b[k]][np.argmin(self.b['v'][self.b[k],2])] for k in 'RL'])
    self.handF=np.array([self.b['v'][self.b[k],1].min() for k in 'RL'])
    self.fps=c['fps'];self.sub=c['sub'];self.it=c['it']
    self.args=[C.c_float(z) for z in [1/(self.fps*self.sub),c['damp'],c['friction'],c['gravity']]]
    self.subframes=np.zeros((self.sub,len(self.v),3),dtype='f')
    self.lib.capture(ptr(self.subframes))
    self.begin=time.perf_counter()
 def resume(self,p,v):
    self.p=f32(p).copy();v=f32(v)
    self.lib.resume_state(len(p),ptr(self.p),ptr(v))
    self.tcp=self.p[self.g].mean(1).astype(float)
 def snapshot(self):
    v=np.empty_like(self.p);self.lib.velocity(len(v),ptr(v))
    return self.p.copy(),v
 def step(self,tcp,offset=None):
    self.tcp=tcp.copy()
    patch=f32(tcp[:,None,:]+(self.off if offset is None else offset))
    self.lib.step(ptr(self.p),len(self.p),ptr(self.tri),len(self.tri),ptr(self.e),len(self.e),self.nmid+len(self.f),ptr(self.coeff),ptr(self.grip),len(self.grip),ptr(patch),self.sub,self.it,*self.args)
 def dist(self,pts):
    p=f32(pts);val=np.empty(p.shape[:-1],'f');self.lib.query(val.size,ptr(p),ptr(val));return val
 def debug(self,i):
    p=self.p;r=self.length(p)[:self.nmid]/self.coeff[:self.nmid,0]
    print(f'{i} t{time.perf_counter()-self.begin:.1f} g {mm(self.tcp[0])} caps {mm(p[self.sh]).ravel()} neck {mm(p[self.seam[0,0]])} range {mm([p[:,1].min(),p[:,1].max(),p[:,2].min()])} max {r.max():.2f}',flush=True)
 def rotated(self,frac=1):
    ang=sign*frac*math.radians(self.cfg.get('yaw',0))
    co=np.cos(ang)[:,None];si=np.sin(ang)[:,None]
    x,y,z=self.off.transpose(2,0,1)
    return np.stack([x*co-y*si,x*si+y*co,z],axis=2)
 def unfold(self,v):
    # Develop circular sections of the open jacket with a shallow backward curve.
    ax=v[:,0];ay=v[:,1]+.604
    alfa=np.arctan2(ax,ay);r=np.hypot(ax,ay)
    radius=self.cfg.get('rad',.158)
    a=self.cfg.get('fan',.12);angle=a*alfa
    R=radius/a
    return np.column_stack([(R+r-radius)*np.sin(angle), (R+r-radius)*np.cos(angle)-R, v[:,2]])
 def prep(self,name,x=.36,y=-.365,z=.93,duration=1.65):
    # Move a separate, open jacket into free space behind the subject; no body or recorded trajectory in its interior.
    p=self.v.copy();p[:,1]=-.30+(p[:,1]+.615)*.771;p[:,2]-=.59
    if self.cfg.get('fan'):
        p=self.unfold(self.v);p[:,1]-=self.cfg.get('depth',.325);p[:,2]+=z-p[self.g][:,:,2].mean()
        self.off=p[self.g]-p[self.g].mean(1,keepdims=True)
    self.resume(p,np.zeros_like(p))
    p0=self.tcp.copy();p1=pair(x,y,z);n=int(self.fps*duration);m=int(self.fps*self.cfg.get('spread',.76))
    for i in range(1,n+1):
        self.step(p0+(p1-p0)*smooth(min(i/m,1)),self.rotated(smooth(min(i/m,1))))
        if i%20==0 or i==n:self.debug(i)
    p,v=self.snapshot()
    np.savez(HERE/(name+'.npz'),p=p,vel=v,off=self.rotated(),cfg=json.dumps(self.cfg))
if __name__=='__main__':
 name=sys.argv[1];args=json.loads((HERE/(name+'.json')).read_text())
 Flow(args.get('cfg',{})).prep(name,**args.get('prep',{}))
