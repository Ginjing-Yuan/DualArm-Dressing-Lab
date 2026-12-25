"""Photographic calibration. Accepts only photographs of a turntable and fixed rig intrinsics."""
from pathlib import Path
import cv2,json, numpy as np
cv2.setNumThreads(1)
BASE=Path(__file__).resolve().parent
def read(p):
    x=cv2.imdecode(np.fromfile(p,dtype=np.uint8),cv2.IMREAD_COLOR)
    if x is None or x.shape!=(960,1600,3):raise ValueError(str(p))
    return x
def reconstruct(uv):
    uv=np.array(uv)
    disp=uv[...,0,0]-uv[...,1,0]
    z=180/disp
    xy=(uv.mean(axis=-2)-[799.5,479.5])*z[...,None]/1500
    return np.concatenate((xy,z[...,None]),axis=-1)
def fixture(p):
    centers=np.zeros((2,3,2,2))
    for k,e in enumerate('LR'):
        im=read(p/f'000_{e}.png')
        h,s,v=cv2.split(cv2.cvtColor(im,cv2.COLOR_BGR2HSV))
        for j,hue in enumerate((30,75,150)):
            n,l,b,xy=cv2.connectedComponentsWithStats(((s>160)&(v>130)&(abs(h.astype(float)-hue)<4)).astype('uint8'))
            pts=xy[1:][b[1:,4]>50]
            assert len(pts)==2
            centers[:,j,k]=pts[pts[:,0].argsort()]
    xyz=reconstruct(centers)
    xyz[:,:,0]-=np.array([-.11,.11])[:,None]
    xyz[:,:,2]-=.55
    return xyz[:,:,[0,2,1]]*[1,1,-1]
def read_profiles(p):
    columns=[]
    for n in range(1,13):
        for e in 'LR':
            im=read(p/f'{n:03}_{e}.png')[:,:,1]
            mask=im>123
            bottom=959-mask[::-1].argmax(axis=0)
            bottom[~mask.any(0)]=-100
            columns.append(bottom+.5)
    return columns
def silhouette(p):
    columns=read_profiles(p)
    ans=[]
    for side in range(2):
        def locate(x,y,area,step):
            x,y=np.meshgrid(np.arange(-area,area+.1*step,step)+x,np.arange(-area,area+.1*step,step)+y)
            z=np.full(x.shape,-np.inf)
            for k in range(12):
                ca,sa=np.cos(k*np.pi/6),np.sin(k*np.pi/6)
                depth=.55+x*sa+y*ca
                for j,b in enumerate((.06,-.06)):
                    u=799.5+1500*(x*ca-y*sa+(-.11,.11)[side]+b)/depth
                    v=np.interp(u,np.arange(1600),columns[2*k+j],left=-100,right=-100)
                    z=np.maximum(z,-(v-479.5)*depth/1500)
            idx=np.unravel_index(z.argmin(),z.shape)
            return x[idx],y[idx],z[idx]
        x,y,z=locate(0,0,.068,.0006)
        ans.append(locate(x,y,.0015,.00005))
    return np.array(ans)
def run():
    offsets={}
    for c in 'ABCDEF':
        p=BASE/'calibration'/c
        tip=silhouette(p)
        marker=fixture(p)
        offsets[c]=(tip[:,None]-marker).tolist()
        print(c,'Image-derived offsets (mm)',np.round(1000*np.array(offsets[c]),2).tolist(),flush=True)
    # Only measurements of the other five reference prints are combined for each test.
    output={c:np.median([np.array(v) for k,v in offsets.items() if k!=c],axis=0).tolist() for c in offsets}
    (BASE/'hand_offsets.json').write_text(json.dumps(output,indent=1))
if __name__=='__main__':run()
