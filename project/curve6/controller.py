"""Fixed-rig RGB-only control; no mesh, no reference frames or test labels.
Curve and track coordinates internally mm; external point data in metres.
Run from the project root. The decision clock is 90 Hz.
"""
from pathlib import Path
import sys,hashlib,json
from concurrent.futures import ThreadPoolExecutor
import numpy as np

def hermite(knots):
    # Uniform material coordinate. Zero tangent at extrema, otherwise
    # use the harmonic mean of adjacent spans in each dimension.
    sec=np.diff(knots,axis=0)
    m=np.zeros_like(knots)
    den=sec[:-1]+sec[1:]
    np.divide(2*sec[:-1]*sec[1:],den,out=m[1:-1],where=sec[:-1]*sec[1:]>0)
    for i,j in [(0,1),(-1,-2)]:
        a=(3*sec[i]-sec[j])*.5
        m[i]=np.sign(sec[i])*np.clip(a*np.sign(sec[i]),0,3*np.abs(sec[i]))
    u=np.arange(8*(len(knots)-1)+1)/8
    k=np.minimum(u.astype(int),len(knots)-2)
    x=(u-k)[:,None]
    h=x*x*(3-2*x)
    return knots[k]*(1-h)+knots[k+1]*h+m[k]*x*(1-x)**2-m[k+1]*x*x*(1-x)

D=Path(__file__).resolve().parent
SRC=D.parent/'pixel6'
sys.path.insert(0,str(SRC))
import pixels as pix
import imagecal

def limit(vec,bound):
    return vec*min(1,bound/max(1e-8,np.linalg.norm(vec)))

def forecast(samples,f):
    """Least squares velocity from up to four separate preceding observations."""
    t=np.array([i for i,x in samples[-4:]],float)
    vs=np.array([x for i,x in samples[-4:]])
    if len(t)<2:return None
    dt=t-t.mean()
    vel=limit(dt@vs/(dt@dt),12.)
    return vs[-1]+(f-t[-1])*vel

def paths(dots):
    # Build ordered local seam chains. A jump across a single invisible tag is
    # legal only if its chord is compatible with two normal marker spacings.
    edges=[[] for _ in dots]
    for i,(k,p,*_) in enumerate(dots):
        for j,(l,q,*_) in enumerate(dots):
            h=(l-k)%8
            if h in (1,2) and 8.0<np.linalg.norm(q-p)/h<21.5:
                edges[i].append((j,h))
    def visit(seq,step):
        if len(seq)>=3 and step[-1]<=8 and min(np.diff(step))==1:
            yield seq,step
        if step[-1]>=8:return
        for j,h in edges[seq[-1]]:
            if j in seq or step[-1]+h>8:continue
            if len(seq)>1:
                x=dots[seq[-1]][1]-dots[seq[-2]][1];y=dots[j][1]-dots[seq[-1]][1]
                if x@y<-.3*np.linalg.norm(x)*np.linalg.norm(y):continue
                if h==2 and step[-1]-step[-2]==2:continue
            yield from visit(seq+[j],step+[step[-1]+h])
    for i in range(len(dots)):yield from visit([i],[0])

class Edge:
    reacquire=True
    def __init__(self):
        self.past=[]
        self.bottoms=[]
        self.hidden_low=None
    def predict_mark(self,k,p,f):
        pts=[]
        for t,dots in reversed(self.past[-4:]):
            target=p if not pts else pts[-1][1]
            avail=[q for l,q,*_ in dots if k==l]
            if not avail:continue
            q=min(avail,key=lambda x:np.linalg.norm(x-target))
            if np.linalg.norm(q-target)<20:pts.append((t,q))
        if len(pts)<2 or f-pts[0][0]>2:return None
        return forecast(pts[::-1],f)
    def fit(self,dots,seq,step,f):
        inds=np.array(step)
        y=np.stack([dots[i][1] for i in seq])
        n=step[-1]+1
        # Quadratic penalized least squares on the material coordinate.
        # The temporal term is downweighted for large innovation (slippage).
        reg=np.diff(np.eye(n),n=2,axis=0)
        mat=.018*reg.T@reg
        rhs=np.zeros((n,3));motion=0
        for j,i in zip(step,seq):
            k,p,area,cost=dots[i]
            w=np.clip(area/16.,.5,1)/(1+cost)
            mat[j,j]+=w;rhs[j]+=w*p
            proj=self.predict_mark(k,p,f)
            if proj is not None:
                prior=.22/(1+(np.linalg.norm(proj-p)/5.)**2)
                mat[j,j]+=prior;rhs[j]+=prior*proj
                motion+=1
        knots=np.linalg.solve(mat,rhs)
        samples=hermite(knots)
        # Monotone Hermite spans cannot invent a deeper minimum between knots.
        # A local tilt change and a tracked predecessor break ties inside
        # one estimated stereo-height resolution element. No lead input here.
        depth=((knots-pix.O*1000)@pix.R.T)[:,2]
        eps=np.clip(np.median(depth)**2/(1500*120)*.16*np.sin(pix.a),.6,1.5)
        heights=knots[:,2]-knots[:,2].min()
        tangent=np.diff(knots,axis=0)
        tangent/=np.maximum(np.linalg.norm(tangent,axis=1,keepdims=True),1.e-6)
        bend=np.r_[0,np.maximum(0,np.diff(tangent[:,2])),0]
        continuity=np.zeros(n)
        if self.bottoms and self.bottoms[-1][0]==f-1:
            _,code,x=self.bottoms[-1]
            for j,i in zip(step,seq):
                if dots[i][0]==code and np.linalg.norm(knots[j]-x)<18:continuity[j]=1.
        # When the best-supported depth in the preceding fitted arc was an
        # interpolated knot and a real tag now confirms that low, release
        # the hold on the old visible tag. Test colour AND spatial continuity.
        low=int(np.argmin(heights))
        lowcode=(dots[seq[0]][0]+low)%8
        recovered=False
        if self.hidden_low is not None and low in step:
            t0,k0,q0=self.hidden_low
            recovered=(t0==f-1 and k0==lowcode and np.linalg.norm(q0-knots[low])<20)
            if recovered and self.reacquire:continuity.fill(0)
        self.hidden_low=(f,lowcode,knots[low]) if low not in step else None
        support=np.zeros(n)
        support[inds]=.08
        weight=bend+.42*continuity+support-.22*heights/eps
        weight[heights>eps]=-np.inf
        j=int(weight.argmax())

        code=(dots[seq[0]][0]+j)%8
        return knots[j],code,samples,dict(recovered=bool(recovered),height_band=float(eps),near=int(sum(heights<=eps)),observations=len(seq),predicted_tags=motion,
                    material_span=n,selected_j=j,interpolated=bool(j not in step))
    def observe(self,matches,hand,f):
        dots=[(k,p*1000,area,float(cost)) for k,p,area,cost in matches if k<8 and np.linalg.norm(p-hand)<.34 and cost<1.65]
        # Discard isolated flashes. Rank by low altitude, available chord
        # support and continuity of colour order, independent of the gate.
        options=list(paths(dots))
        pick=None
        if options:
            def rank(cand):
                seq,steps=cand
                return (min(dots[i][1][2] for i in seq),-len(seq),steps[-1]-len(seq),sum(dots[i][3] for i in seq))
            seq,step=min(options,key=rank)
            pick=self.fit(dots,seq,step,f)
        self.past.append((f,dots))
        if len(self.bottoms)>=2:
            t,tag,prev=self.bottoms[-1]
            if f-t<=2 and t-self.bottoms[-2][0]<=2:
                past=[(i,x) for i,k,x in self.bottoms[-4:] if i>=t-3 and k==tag]
                if len(past)<2:past=[(i,x) for i,k,x in self.bottoms[-2:]]
                nxt=forecast(past,t+1)
                pred=prev+(.50 if f==t+1 else .75)*(nxt-prev)
                if pick is None or (pick[0][2]>pred[2]+8 and not any(k==tag and np.linalg.norm(q-pred)<28 for k,q,*_ in dots)):
                    return pred*.001,2,None,[],dict(extrapolation=f-t,observations=0)
        if pick is None:return None,0,None,[],dict(observations=0)
        p,code,samples,diagnostic=pick
        self.bottoms.append((f,code,p))
        return p*.001,1,int(code),(samples*.001).tolist(),diagnostic

def sequence(c,hand,found):
    edges=[Edge(),Edge()];rows=[];trigger=run=0
    for f in sorted(t for t in found if t>=76):
        obs=[edge.observe(found[f][s],hand[s],f) for s,edge in enumerate(edges)]
        pts,kind,idx,curves,diag=map(list,zip(*obs))
        lead=[float((h[1]-p[1])*1000) if p is not None else None for p,h in zip(pts,hand)]
        below=[float((h[2]-p[2])*1000) if p is not None else None for p,h in zip(pts,hand)]
        ok=1 in kind and all(x is not None and 8<=x<=22 and b>0 for x,b in zip(lead,below))
        run=run+1 if ok and f>=78 else 0
        if run>=3 and not trigger:trigger=f
        rows.append(dict(frame=f,rims=[None if p is None else p.tolist() for p in pts],kind=kind,idx=idx,counts=[z['observations'] for z in diag],lead=lead,below=below,run=run,curves=curves,diag=diag))
    return dict(code=c,hands=hand.tolist(),frames=rows,trigger=trigger)
def trial(c,offset,last=None):
    d=SRC/'photos'/c
    frames=sorted(int(p.stem.split('_')[0]) for p in d.glob('*_L.png'))
    if last:frames=[f for f in frames if f<=last]
    assert frames==[*range(1,13),*range(76,frames[-1]+1)]
    with ThreadPoolExecutor(5) as pl:found=dict(zip(frames,pl.map(pix.detect,[(d,f) for f in frames])))
    hand=pix.hands([found[f] for f in frames[:12]],offset)
    return sequence(c,hand,found)
def run():
    offsets=json.loads((SRC/'hand_offsets.json').read_text())
    cases={c:trial(c,np.array(offsets[c])) for c in 'ABCDEF'}
    gates={c:v['trigger'] for c,v in cases.items()}
    print('Image gates:',gates,flush=True)
    for name,v in [('detection',cases),('gates',gates)]:
        (D/(name+'.json')).write_text(json.dumps(v,allow_nan=False),encoding='utf8')
    files=[D/f for f in ['detection.json','gates.json','controller.py']]+[SRC/f for f in ['pixels.py','imagecal.py','hand_offsets.json']]
    (D/'locked.json').write_text(json.dumps({str(p.relative_to(D.parent)):hashlib.sha256(p.read_bytes()).hexdigest() for p in files},indent=2))
if __name__=='__main__':run()
