"""RGB-only controller. Inputs: photos, image-based calibration, fixed rig.
No simulator, body data, garment geometry, outcome labels, or depth buffer."""
from imagecal import BASE,read,reconstruct
import cv2, numpy as np, json,hashlib
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
import sys
PALETTE=np.array([0,19,44,64,86,108,139,161,30,75,150])
a=np.radians(65)
R=np.array([[1,0,0],[0,-np.sin(a),-np.cos(a)],[0,np.cos(a),-np.sin(a)]])
O=np.array([0.,-1.,1.7])
def project(p):
    if p is None:return None
    q=(np.array(p)-O)@R.T
    xy=np.array([799.5,479.5])+q[:2]*1500/q[2]
    return (xy+np.array([[90.,0.],[-90.,0.]])/q[2]).tolist()
def candidates(path):
    bgr=read(path)
    h,s,v=cv2.split(cv2.cvtColor(bgr,cv2.COLOR_BGR2HSV))
    n,l,boxes,ct=cv2.connectedComponentsWithStats(((s>180)&(v>185)).astype('uint8'))
    dots=[]
    for i,(x,y,w,t,size) in enumerate(boxes[1:],1):
        if size<6 or max(w,t)>18:continue
        box=np.s_[y:y+t,x:x+w]
        sel=l[box]==i
        hue=np.median((h[box][sel].astype(int)+10)%180-10)
        diff=abs(PALETTE-hue)
        k=int(diff.argmin())
        if diff[k]>4 or (k>=8 and size<20) or (k<8 and size>65):continue
        # use the colour contrast of the antialiased contour as fractional coverage
        roi=np.s_[max(0,y-1):y+t+1,max(0,x-1):x+w+1]
        dh=np.abs((h[roi].astype(float)-PALETTE[k]+90)%180-90)
        weight=((v[roi]/255.)**2.2*(s[roi]/255.)**1.3)*np.clip((12-dh)/8,0,1)
        weight*=((l[roi]==0)|(l[roi]==i))
        m=cv2.moments(weight)
        if m['m00']<3:continue
        u=max(0,x-1)+m['m10']/m['m00']; vv=max(0,y-1)+m['m01']/m['m00']
        dots.append((k,u,vv,float(size)))
    return dots
def detect(job):
    d,f=job
    left,right=[candidates(d/f'{f:03}_{e}.png') for e in 'LR']
    pairs=[]
    for i,(k,u,v,size) in enumerate(left):
        for j,(k2,x,y,area) in enumerate(right):
            if k!=k2 or abs(v-y)>1.5 or not 118<u-x<248:continue
            if max(area,size)>2.8*min(area,size):continue
            side=int(u+x>1599)
            p=reconstruct([[u,v],[x,y]])@R+O
            if abs(p[0])<.08 or abs(p[0])>.58:continue
            cost=abs(v-y)+.65*abs(np.log(size/area))
            pairs.append((cost,i,j,side,k,p,min(area,size)))
    used=set();result=[[],[]]
    for cost,i,j,side,k,p,size in sorted(pairs,key=lambda x:x[0]):
        if i in used or -j-1 in used:continue
        used.update((i,-j-1))
        result[side].append((k,p,size,cost))
    return result
def hands(cal,offset):
    out=[]
    for s in range(2):
        estimates=[]
        for j in range(3):
            pts=[p for a in cal for k,p,area,cost in a[s] if k==8+j]
            if len(pts)>=5:estimates.append(np.median(pts,axis=0)+offset[s,j])
        if len(estimates)<2:raise ValueError('Hand not reliably visible')
        out.append(np.median(estimates,axis=0))
    return np.array(out)
def bottom(matches,hand,history,f):
    dots=[(k,p,area) for k,p,area,cost in matches if k<8 and np.linalg.norm(p-hand)<.34 and cost<1.65]
    # Neighbouring beads follow the cyclic sequence of eight colours.
    good=[]
    for k,p,area in dots:
        if any((j-k)%8 in (1,7) and .005<np.linalg.norm(q-p)<.033 for j,q,_ in dots):
            good.append((p[2],k,p))
    best=min(good,key=lambda x:x[0]) if good else None
    if history and f-history[-1][0]<=2 and len(history)>=2:
        t,code,prev=history[-1]
        t0,_,last=history[-2]
        delta=(prev-last)/(t-t0)
        pred=prev+(.50 if f==t+1 else .75)*delta*min(1,.012/max(1e-8,np.linalg.norm(delta)))
        # A disappearing low bead can be bridged briefly. Never let a
        # prediction count as a new direct observation.
        if best is None or (best[0]>pred[2]+.008 and not any(k==code and np.linalg.norm(p-pred)<.028 for _,k,p in good)):
            return pred,2,None,len(good)
    if best is None:return None,0,None,len(good)
    _,code,p=best
    history.append((f,code,p))
    return p,1,code,len(good)
def trial(c,offset):
    d=BASE/'photos'/c
    frames=sorted(int(p.stem.split('_')[0]) for p in d.glob('*_L.png'))
    assert frames==[*range(1,13),*range(76,frames[-1]+1)]
    with ThreadPoolExecutor(5) as pl:found=dict(zip(frames,pl.map(detect,[(d,f) for f in frames])))
    hand=hands([found[f] for f in frames[:12]],offset)
    history=[[],[]];run=trigger=0;rows=[]
    for f in frames[12:]:
        pred=[bottom(found[f][s],hand[s],history[s],f) for s in range(2)]
        pts,kind,idx,counts=map(list,zip(*pred))
        lead=[float((h[1]-p[1])*1000) if p is not None else None for p,h in zip(pts,hand)]
        below=[float((h[2]-p[2])*1000) if p is not None else None for p,h in zip(pts,hand)]
        ok=1 in kind and all(x is not None and 8<=x<=22 and b>0 for x,b in zip(lead,below))
        run=run+1 if ok and f>=78 else 0
        if run>=3 and not trigger:trigger=f
        rows.append(dict(frame=f,rims=[None if p is None else p.tolist() for p in pts],kind=kind,idx=idx,counts=counts,lead=lead,below=below,run=run))
    return dict(code=c,hands=hand.tolist(),frames=rows,trigger=trigger)
def main():
    offsets=json.loads((BASE/'hand_offsets.json').read_text())
    cases={}
    for c in 'ABCDEF':
        cases[c]=case=trial(c,np.array(offsets[c]))
        print(c,'gate',case['trigger'],'longest',max(z['run'] for z in case['frames']),flush=True)
    return cases
if __name__=='__main__':
    cases=main()
    if '--inspect' in sys.argv:
        (BASE/'image_check.json').write_text(json.dumps(cases,allow_nan=False))
    else:
        locked={}
        for key,value in [('detection',cases),('gates',{c:a['trigger'] for c,a in cases.items()})]:
            data=json.dumps(value,allow_nan=False,indent=1).encode('utf8')
            (BASE/(key+'.json')).write_bytes(data)
            locked[key+'.json']=hashlib.sha256(data).hexdigest()
        for name in ('pixels.py','imagecal.py','hand_offsets.json'):
            locked[name]=hashlib.sha256((BASE/name).read_bytes()).hexdigest()
        (BASE/'locked.json').write_text(json.dumps(locked,indent=1))
