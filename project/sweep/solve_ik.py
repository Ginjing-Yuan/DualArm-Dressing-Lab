"""Dual NERO IK for a recorded placket path. Run: python sweep/solve_ik.py sweep/NAME.npz
Output poses are in fit6/nero_fit units. Joint speed checks use the original trial fps.
This is kinematic validation, not a test of actual finger force or a collision certificate.
"""
from pathlib import Path
import csv, json, sys, argparse
import numpy as np
HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent/'fit6'))
import nero_fit as nf
from model import SIDE, FLANGE
p = nf.p
YBASE = -.28 + (nf.WALL_MM - nf.SPACER_MM)*.001
REF_YAW = 127.
# Each 1 rad joint step and each 0.25 m slide step have equal regularization cost.
LENGTH = .25
LO = np.r_[(-p.XMAX+.004)/LENGTH,(p.ZMIN+.008)/LENGTH,p.LO+.0009]
HI = np.r_[(p.XMAX-.004)/LENGTH,(p.ZMAX-.008)/LENGTH,p.HI-.0009]
SCALE = np.r_[LENGTH*1000,LENGTH*1000,np.full(7,180./np.pi)]
assert np.allclose([j[4] for j in p.NERO], [0,0,1])
def zrot(ang):
    c,s = np.cos(ang),np.sin(ang)
    r = np.zeros(np.shape(c)+(3,3))
    r[...,0,0] = r[...,1,1] = c
    r[...,0,1] = -s
    r[...,1,0] = s
    r[...,2,2] = 1.
    return r

def angle(R,T):
    D = R @ T.swapaxes(-1,-2)
    return np.degrees(np.arccos(np.clip((np.trace(D,axis1=-2,axis2=-1)-1)*.5,-1,1)))

def patch_rot(a,length):
    # Best-fit proper rotation of the gripped patch, relative to the 127° reference.
    yaw=np.asarray(a['yaw'],float) if 'yaw' in a else np.array(REF_YAW)
    if yaw.ndim==1 and yaw.size==length: yaw=yaw[:,None]
    yaw=np.broadcast_to(yaw,(length,2))
    cmd=zrot(np.radians((yaw-REF_YAW)*[-1.,1.]))
    if not all(k in a for k in ('v','g','rest')):return None,cmd,yaw
    g=a['g']; v=a['v'][:,g].astype(float); v-=v.mean(2,keepdims=True)
    ref=a['rest'][g].astype(float); ref-=ref.mean(1,keepdims=True)
    ref=ref @ zrot(np.radians(np.array([REF_YAW,-REF_YAW])))
    u,s,vt=np.linalg.svd(v.swapaxes(-1,-2) @ ref)
    if (s[...,1]<1e-8).any():raise ValueError('Degenerate contact patch')
    u[...,2] *= np.linalg.det(u@vt)[...,None]
    return u@vt,cmd,yaw

def batch_fk(k,q):
    n=len(q); origins=[]; axes=[]
    frame = np.repeat(SIDE[None],n,axis=0)
    frame[:,:3,3] += np.column_stack((q[:,0]*LENGTH,np.full(n,YBASE),q[:,1]*LENGTH))
    z=zrot(q[:,2:])
    for j,joint in enumerate(p.NERO):
        frame=frame@joint[3]
        origins.append(frame[:,:3,3]); axes.append(frame[:,:3,2].copy())
        frame[:,:3,:3]=frame[:,:3,:3]@z[:,j]
    frame=frame@FLANGE
    R=frame[:,:3,:3]
    xyz=frame[:,:3,3]+R@p.TCP[k]
    J=np.zeros((n,6,9))
    J[:,0,0]=J[:,2,1]=1.
    J[:,3:,2:]=np.stack(axes,2)
    J[:,:3,2:]=np.cross(np.stack(axes,1),xyz[:,None]-np.stack(origins,1)).swapaxes(1,2)/LENGTH
    return xyz,R,J

def smooth(q,width):
    x=np.arange(-width,width+1)/width
    w=np.exp(-3*x*x);w/=w.sum()
    return np.stack([np.convolve(np.pad(col,width,mode='edge'),w,mode='valid') for col in q.T],axis=1)

def project(k,q,path,orient,nit=65):
    # Damped least squares with component bounds on all nine axes.
    q=np.clip(q,LO,HI);idy=np.arange(len(q))
    for _ in range(nit):
        xyz,R,J=batch_fk(k,q)
        D=orient @ R.swapaxes(-1,-2)
        w=(D[:,[2,0,1],[1,2,0]]-D[:,[1,2,0],[2,0,1]])*.5
        theta=np.arccos(np.clip((np.trace(D,axis1=1,axis2=2)-1)*.5,-1,1))
        w*=np.maximum(theta,1e-9)[:,None]/np.maximum(np.sin(theta),1e-9)[:,None]
        err=np.column_stack(((path-xyz)/LENGTH,w))
        active=(np.linalg.norm(err,axis=1)>1e-9)|(theta>.000001)
        if not active.any():break
        ii=idy[active]
        q1=q[active]; J=J[active]; err=err[active]
        for _a in range(10):
            JT=J.swapaxes(-1,-2)
            dq=(JT@np.linalg.solve(J@JT+.00002*np.eye(6),err[:,:,None]))[:,:,0]
            block=((q1<LO+1e-8)&(dq<0))|((q1>HI-1e-8)&(dq>0))
            if not block.any():break
            J*=~block[:,None,:]
        q[ii]=np.clip(q1+dq/np.maximum(1,np.linalg.norm(dq,axis=1,keepdims=True)/.21),LO,HI)
    return q

def fit(k,path,orient,fps):
    with np.load(nf.HERE/'F2Lb.npz') as a: ref=a['track'][:,k]
    # A new simulation may hold the initial grasp fixed during wrist rotation.
    extra=np.flatnonzero(np.linalg.norm(path-path[0],axis=1)>1.e-7)
    prefix=int(extra[0]-1) if len(extra) else 0
    it=np.maximum(np.arange(len(path))-prefix,0)
    if it[-1]<len(ref) and np.linalg.norm(ref[it]-path,axis=1).max()<.24:
        q=np.load(nf.HERE/'F2Lb_q.npy')[it,k].copy()
        q[:,:2]+=(path-ref[it])[:,[0,2]]*1e3
        q=q/SCALE
    else:
        idx=np.argmin(abs(path[:,1,None]-(nf.P0[:,k,1]+YBASE+.28)[None]),axis=1)
        q=nf.Q0[idx,k].copy()
        q[:,:2]+=(path-nf.P0[idx,k])[:,[0,2]]*1e3
        q=smooth(q/SCALE,19)
    best=np.inf
    for width in (0,36,24,18,14,10,8,6,4,3):
        q=project(k,smooth(q,width) if width else q,path,orient)
        xyz,R,_=batch_fk(k,q)
        err=np.linalg.norm(xyz-path,axis=1)
        drot=angle(R,orient)
        speed=nf.score(q*SCALE,fps)
        score=max(err.max()*1e5,drot.max()*1e2,speed)
        if score<best:
            best=score; sol=q.copy()
        if score<.97:break
        if score>1.e2 and width==36:break
    return sol*SCALE,best

def estimate(track, patch, cmd, fps, max_speed=False,refine=False):
    qs=[];modes=[]
    for k in range(2):
        modes_k=[]
        if patch is not None:modes_k.append(('patch',patch[:,k]))
        modes_k.append(('command',cmd[:,k]))
        modes_k.append(('base127',np.broadcast_to(np.eye(3),(len(track),3,3))))
        best=None
        for mode,rel in modes_k:
            target=rel@nf.ROT[k]
            q,score=fit(k,track[:,k],target,fps)
            xyz,R,_=batch_fk(k,q/SCALE)
            if (np.linalg.norm(xyz-track[:,k],axis=1).max()>1e-6 or
                angle(R,target).max()>.001 or not np.isfinite(score)):
                continue
            if refine and score>=.987:
                from ik_smooth import improve
                bad=np.flatnonzero(np.max(abs(np.radians(np.diff(q[:,2:],axis=0))*fps)/p.VMAX,axis=1)>.98)
                if len(bad):
                    q=improve(k,q,track[:,k],target,fps,min(88,max(43,int(bad[-1])+11)))
                    score=nf.score(q,fps)
            if best is None or score<best[0]: best=(score,mode,q)
            if not max_speed or score<=1.:break
        if best is None:
            raise RuntimeError('No accurate bounded IK on arm '+str(k))
        qs.append(best[2]); modes.append(best[1])
    return np.stack(qs,axis=1),modes

def check(track,q,fps,patch,cmd,modes):
    errors=[]; fields=[]
    for k in range(2):
        # Independent URDF forward kinematics and exact angular separation.
        flange=np.array([p.fk(np.radians(row[2:]))['flange'] for row in q[:,k]])
        R=flange[:,:3,:3]
        position=flange[:,:3,3]+R@p.TCP[k]+np.column_stack(
            [q[:,k,0]*.001,np.full(len(q),YBASE),q[:,k,1]*.001])
        err=np.linalg.norm(position-track[:,k],axis=1)*1.e3
        rel=R@nf.ROT[k].T
        dc=angle(rel,cmd[:,k])
        dp=angle(rel,patch[:,k]) if patch is not None else np.full(len(q),np.nan)
        match={'patch':dp,'command':dc,'base127':angle(rel,np.eye(3))}[modes[k]]
        speed=np.abs(np.diff(q[:,k],axis=0,prepend=q[:1,k]))*fps
        frac=np.max(np.radians(speed[:,2:])/p.VMAX,axis=1)
        if (not np.isfinite(nf.score(q[:,k],fps)) or err.max()>.001 or match.max()>.001):
            raise ValueError(('Out of limits or missed target',k,err.max(),match.max()))
        details={
           'side':('R','L')[k], 'orientation_source':modes[k],
           'max_tcp_mm':float(err.max()), 'max_target_deg':float(match.max()),
           'max_command_deg':float(dc.max()), 'max_patch_deg':float(dp.max()) if patch is not None else None,
           'peak_joint_speed_rad_s':float(np.radians(speed[:,2:]).max()),
           'joint_speed_fraction':float(frac.max()), 'peak_xz_slide_m_s':(speed[:,:2].max(0)*.001).tolist(),
           'speed_violation_frames':(np.flatnonzero(frac>1.)+1).tolist(),
           'min_slide_xz_mm':q[:,k,:2].min(0).tolist(),'max_slide_xz_mm':q[:,k,:2].max(0).tolist()}
        if patch is not None:
            details['patch_error_over_1deg_frames']=(np.flatnonzero(dp>1.)+1).tolist()
        errors.append(details)
        fields.append(np.column_stack((err,match,dp,dc,frac,q[:,k])))
    return errors,np.concatenate(fields,axis=1)

def run(file,prefix=None,prefer_speed=False,refine=False):
    file=Path(file)
    if not file.exists():file=HERE/file.with_suffix('.npz')
    with np.load(file) as a:
        track=np.asarray(a['track'],float)
        fps=float(a['fps']) if 'fps' in a else 90.
        patch,cmd,yaw=patch_rot(a,len(track))
    q,modes=estimate(track,patch,cmd,fps,prefer_speed,refine)
    checks,values=check(track,q,fps,patch,cmd,modes)
    stem=HERE/(prefix or file.stem)
    result=dict(input=file.name,frames=len(q),fps=fps,arms=checks,
        reference='fit6/nero_fit.ROT at 127 deg on the same two rest patches. +Z rotation, R negative, L positive. Patch target is a rigid least-squares fit. Tool-to-patch registration is assumed, not measured.',
        scope='NERO FK, joint travel, joint speeds and slide travel. Slide speeds reported only. No finger contact, collision or load validation. One-based frame numbers.')
    np.save(str(stem)+'_q.npy',q)
    Path(str(stem)+'_ik.json').write_text(json.dumps(result,ensure_ascii=False,indent=2),encoding='utf8')
    with open(str(stem)+'_ik.csv','w',encoding='utf-8-sig',newline='') as f:
        w=csv.writer(f)
        names=['TCP误差mm','目标姿态误差deg','相对夹片偏角deg','相对偏航指令角差deg','最大关节速度占限值比例','横滑台mm','竖滑台mm']+['关节%d度'%i for i in range(1,8)]
        w.writerow(['帧','时间s','右侧指令偏航角度','左侧指令偏航角度']+[side+name for side in ['右_','左_'] for name in names])
        for i,row in enumerate(values):w.writerow([i+1,round(i/fps,7),*yaw[i],*np.round(row,9)])
    print(stem.name,'N',len(q),'mode',modes,flush=True)
    for r in checks:
        print(r['side'],'FK mm',round(r['max_tcp_mm'],8),'patch deg',r['max_patch_deg'],
              'speed ratio',round(r['joint_speed_fraction'],4),'over frames',len(r['speed_violation_frames']),flush=True)
    return q,result

if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('file')
    parser.add_argument('--prefix',help='Output stem, relative to sweep/')
    parser.add_argument('--prefer-speed',action='store_true',help='Permit orientation fallback when the patch fit exceeds joint speed limits')
    parser.add_argument('--refine',action='store_true',help='Fit redundant axes to remove joint speed violations while preserving exact TCP poses')
    run(**vars(parser.parse_args()))

