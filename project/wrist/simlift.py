"""Independent forward jacket experiments, world coordinates in m, knots in mm."""
from pathlib import Path
import sys
HOME=Path(__file__).resolve().parent
sys.path.insert(0,str(HOME.parent/'shoulder'))
from flow import *
from landmark_log import sleeve_metrics,coverage
def setup(args):
    a=dict(np.load(HERE/(args['start']+'.npz')))
    f=Flow({**json.loads(str(a['cfg'])),**args.get('physics',{})})
    f.off=a['off'];f.resume(a['p'],a['vel'])
    return f
def trajectory(first,keys):
    v=first;init=np.stack([v[:,0]*sign,v[:,1],v[:,2]],1)*1000
    track=np.stack([line([[0,*r],*keys]) for r in init],axis=1);track[:,:,0]*=sign
    return track*.001
def output(name,f,frames,track,stage,**other):
    v=np.array(frames)
    np.savez(HOME/(name+'.npz'),v=v,stage=stage,track=track,turn_tri=f.tri,g=f.g,rest=f.v,fps=f.fps,**other)
    report(name)
def report(name):
    a=np.load(HOME/(name+'.npz'))
    V=a['v'];b=np.load(ROOT/'standing_lab/patient.npz')
    _,_,_,_,t=pattern()
    m=sleeve_metrics(V,b,t)
    print('metrics',list(m),flush=True)
    for k in ['armhole','sleeve_count','threaded']:
        if k in m:print(k,np.max(m[k],axis=0),m[k][-1],flush=True)
    for i in range(0,len(V),30):
        print('i',i,'caps',mm(V[i,[t[s+'_shoulder'][-1] for s in 'RL']]).ravel(),flush=True)
def run(n):
    args=json.loads((HOME/(n+'.json')).read_text())
    f=setup(args)
    path=trajectory(f.tcp,args['keys'])
    frames=[f.p.copy()];stage=['align']
    for i,p in enumerate(path[1:],1):
        f.step(p,f.off)
        frames.append(f.p.copy());stage.append('align' if i<=args.get('gate',60) else 'lift')
        if i%15==0 or i==len(path)-1:
            f.debug(i)
            if (f.length(f.p)[:f.nmid]/f.coeff[:f.nmid,0]).max()>2.5:break
    output(n,f,frames,path[:len(frames)],stage)
if __name__=='__main__':run(sys.argv[-1])
