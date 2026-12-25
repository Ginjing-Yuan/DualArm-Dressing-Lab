"""Fit dual NERO arms to arbitrary placket points, holding both tool rotations fixed.

    python fit6/nero_fit.py fit6/trial.npz A1
    blender -b --factory-startup --python-exit-code 1 --python fit6/nero_fit.py -- fit6/trial.npz A1 --reuse

Python code can use q, geo = hardware(track, fps). Each geo[i] is a pair
of world-space vertices in metres and triangle indices, including the rails.
The collision verifier uses the original CAD, not the optical convex meshes.
"""
from pathlib import Path
import sys
import argparse
import json
import csv
import numpy as np

HERE=Path(__file__).resolve().parent
ROOT=HERE.parent
REF=ROOT/'wrist'
for folder in (ROOT/'roundtrip',REF): 
    if str(folder) not in sys.path:sys.path.append(str(folder))
import robot_pair as p
POSES=[[-15.,-30.],[20.,45.]]
ROT=np.asarray([p.pose_matrix(k,*pose) for k,pose in enumerate(POSES)])
Q0=np.load(REF/'Twill120_q.npy')
with np.load(REF/'Twill120.npz') as src:P0=src['track'].astype(float)
from robot_geometry import RobotGeometry
WALL_MM=55.
SPACER_MM=25.


def build_robots(q,track,scale,wall_mm=WALL_MM,spacer_mm=SPACER_MM):
    """Wall/rails move in +Y. An extended mounting plate moves each base toward -Y."""
    tips,mount=p.build_robots(q,np.asarray(track)-[0,(wall_mm-spacer_mm)*.001,0],scale)
    for tip in tips:
        base=tip
        while 'NERO base_link' not in base.name:base=base.parent
        plate=next(o for o in base.parent.children if '安装面' in o.name)
        plate.scale.y*=(12.+spacer_mm)/12.
        plate.location.y-=spacer_mm*.0005
        base.location.y-=spacer_mm*.001
    mount.location.y+=float(wall_mm)*.001/scale
    return tips,mount


def joint_path(k,track,anchor=None,span=.335,seed=0):
    """March both ways from the same Twill120 branch, enforcing rail travel."""
    R=ROT[k];delta=R@(p.TCP[k]-p.MOUNT[k]);nominal=Q0[seed,k]
    joint_seed=np.radians(nominal[2:])
    if anchor is None:anchor=int(np.argmin(abs(track[:,1]-P0[seed,k,1])))
    out=np.empty((len(track),9))
    def get(i,start):
        goal=track[i]
        sid=np.sign(1-2*k)*min(span,p.XMAX-.004-abs(goal[0]-delta[0]))
        row=p.step_ik(k,goal,R,sid,start)
        cap=np.clip(row[1]*.001,p.ZMIN+.008,p.ZMAX-.008)
        if abs(cap-row[1]*.001)>1.e-9:
            try:row=p.step_ik(k,goal,R,sid,start,cap)
            except ValueError:row=p.step_ik(k,goal,R,None,start,cap)
        return row
    out[anchor]=get(anchor,joint_seed)
    for direction in (-1,1):
        for i in range(anchor+direction,len(track) if direction==1 else -1,direction):
            out[i]=get(i,np.radians(out[i-direction,2:]))
    return out


def smooth(k,track,q,width):
    weights=np.arange(-width,width+1)/width
    weights=np.exp(-3.*weights*weights)
    weights/=weights.sum()
    guess=np.array([np.convolve(np.pad(a,width,mode='edge'),weights,mode='valid') for a in q[:,2:].T]).T
    out=np.empty_like(q)
    R=ROT[k];delta=R@(p.TCP[k]-p.MOUNT[k])
    for i,goal in enumerate(track):
        a=np.radians(guess[i])
        row=p.step_ik(k,goal,R,None,a)
        sid=None
        if abs(row[0])>p.XMAX*1000-4:
            sid=goal[0]-delta[0]-np.sign(row[0])*(p.XMAX-.004)
            row=p.step_ik(k,goal,R,sid,a)
        cap=np.clip(row[1]*.001,p.ZMIN+.008,p.ZMAX-.008)
        if abs(cap-row[1]*.001)>1.e-9:
            row=p.step_ik(k,goal,R,sid,a,cap)
            if abs(row[0])>p.XMAX*1000-4:
                sid=goal[0]-delta[0]-np.sign(row[0])*(p.XMAX-.004)
                row=p.step_ik(k,goal,R,sid,a,cap)
        out[i]=row
    return out


def score(q,fps):
    if (not np.isfinite(q).all() or (np.abs(q[:,0])>p.XMAX*1000).any() or
        (q[:,1]<p.ZMIN*1000).any() or (q[:,1]>p.ZMAX*1000).any() or
        (np.radians(q[:,2:])<p.LO).any() or (np.radians(q[:,2:])>p.HI).any()):return float('inf')
    return float(np.max(np.abs(np.radians(np.diff(q[:,2:],axis=0)))*fps/p.VMAX,initial=0.))


def fit_arm(k,track,fps):
    # Preserve all seven joint angles exactly when the target differs only by
    # feasible changes of X and Z slides. Otherwise solve the new path.
    n=len(track)
    if n<=len(Q0) and np.max(np.abs(P0[:n,k,1]-track[:,1]))<1.e-9:
        q=Q0[:n,k].copy()
        q[:,:2]+=(track-P0[:n,k])[:,[0,2]]*1000.
        if score(q,fps)<=1.:return q
    best=float('inf')
    err=None
    for seed in (0,55,153,110):
        try:raw=joint_path(k,track,seed=seed)
        except (ValueError,np.linalg.LinAlgError) as e:
            err=e
            continue
        for width in (0,32,48,16):
            try:q=raw if not width else smooth(k,track,raw,width)
            except (ValueError,np.linalg.LinAlgError) as e:
                err=e
                continue
            val=score(q,fps)
            if val<best:
                best=val
                solution=q
                if best<.97:return solution
    if not np.isfinite(best):raise RuntimeError(('IK failure for arm','AB'[k],err))
    return solution


def plan(track,fps=90.,wall_mm=WALL_MM,spacer_mm=SPACER_MM):
    track=np.asarray(track,dtype=float)
    if not len(track) or track.shape[1:]!=(2,3) or not np.isfinite(track).all() or fps<=0.:raise ValueError('Invalid track or fps')
    local=track-[0,(wall_mm-spacer_mm)*.001,0]
    q=np.stack([fit_arm(k,local[:,k],fps) for k in range(2)],axis=1)
    validate(track,q,fps,wall_mm,spacer_mm)
    return q


def validate(track,q,fps,wall_mm=WALL_MM,spacer_mm=SPACER_MM):
    if q.shape!=(len(track),2,9):raise ValueError('Invalid q')
    maxima=[]
    for k in range(2):
        fraction=score(q[:,k],fps)
        if not np.isfinite(fraction):raise ValueError('Joint or slide limits exceeded')
        links=np.array([p.fk(np.radians(row[2:]))['flange'] for row in q[:,k]])
        R=links[:,:3,:3]
        pos=links[:,:3,3]+R@p.TCP[k]+np.stack([q[:,k,0]*.001,np.full(len(q),-.28+(wall_mm-spacer_mm)*.001),q[:,k,1]*.001],axis=1)
        error=np.linalg.norm(pos-track[:,k],axis=1)
        residual=np.linalg.norm(R-ROT[k],axis=(1,2))/np.sqrt(2.)
        maxima.append({'tcp_mm':float(error.max()*1e3),'rotation_deg':float(np.degrees(residual.max())),
                       'peak_fraction_of_joint_speed_limit':fraction})
        if error.max()>1.e-6 or residual.max()>1.e-6:raise ValueError(('FK mismatch',k,maxima[-1]))
    return maxima


def occluders(q,fps=90.,wall_mm=WALL_MM,spacer_mm=SPACER_MM):
    """Original 115-part enclosing geometry, transformed with calibrated analytic FK."""
    geo=RobotGeometry(REF/'pilot0_occlusion.npz')
    reference=geo.transforms[0].astype(float)
    transforms=np.repeat(reference[None],len(q),axis=0)
    # The original CAD includes link-local STL offsets. Derive those offsets
    # from its first exported frame instead of assuming URDF vertex origins.
    assert len(geo.names)==115
    for k,(start,carriage,base,end) in enumerate(((13,34,40,76),(76,97,103,115))):
        assert geo.names[base].endswith('NERO base_link')
        assert geo.names[base+8].endswith('NERO flange')
        T0=np.array(list(p.fk(np.radians(Q0[0,k,2:])).values()))
        T0[:,:3,3]+=[Q0[0,k,0]*.001,-.28,Q0[0,k,1]*.001]
        T=np.array([list(p.fk(np.radians(row[2:])).values()) for row in q[:,k]])
        T[:,:,:3,3]+=np.stack([q[:,k,0]*.001,np.full(len(q),-.28),q[:,k,1]*.001],axis=1)[:,None,:]
        changes=T@np.linalg.inv(T0)
        transforms[:,start:base+1,0,3]+=(q[:,k,0]-Q0[0,k,0])[:,None]*.001
        transforms[:,carriage:base+1,2,3]+=(q[:,k,1]-Q0[0,k,1])[:,None]*.001
        j=base+1
        local=np.concatenate((reference[j:end],np.tile([[[0.,0.,0.,1.]]],(end-j,1,1))),axis=1)
        transforms[:,j:end]=changes[:,np.minimum(np.arange(end-j),7),:3]@local
        assert geo.names[carriage+1].endswith('安装面')
        transforms[:,carriage+1,1,:3]*=(12.+spacer_mm)/12.
        transforms[:,carriage+1,1,3]-=spacer_mm*.0005
        transforms[:,base:end,1,3]-=spacer_mm*.001
    transforms[:,:,1,3]+=float(wall_mm)*.001
    geo.transforms=transforms.astype('f')
    geo.fps=float(fps)
    return geo


def hardware(track,fps=90.,wall_mm=WALL_MM,spacer_mm=SPACER_MM):
    q=plan(track,fps,wall_mm,spacer_mm)
    return q,occluders(q,fps,wall_mm,spacer_mm)


def patient(code):
    actual=Path(code)
    if actual.is_file():return actual.resolve()
    body=HERE/(code.upper()+'_body.npz')
    if len(code)==1 and not body.is_file():body=ROOT/'batch18'/body.name
    return body


def audit(file,body,q,track,fps,residual,wall_mm,spacer_mm):
    import bpy
    import importlib.util
    # Load just the generic mesh utilities; no batch18 assets are written.
    spec=importlib.util.spec_from_file_location('fit6_mesh_check',ROOT/'batch18'/'collision_check.py')
    cc=importlib.util.module_from_spec(spec)
    spec.loader.exec_module(cc)
    prefix=str(file.with_suffix(''))

    class Full(cc.Replay):
        def __init__(self):
            bpy.ops.wm.read_factory_settings(use_empty=True)
            self.q,self.track,self.fps=q,track,fps
            self.sc=bpy.context.scene
            tips,_=build_robots(q,track,cc.SCALE,wall_mm,spacer_mm)
            self.sc.frame_set(1)
            graph=bpy.context.evaluated_depsgraph_get()
            objects=[o for o in self.sc.objects if o.type=='MESH']
            self.parts=[cc.Part(o,graph) for o in objects]
            self.mats=np.empty((len(q),len(objects),3,4))
            self.tcp=np.empty_like(track,dtype=float)
            for i in range(len(q)):
                self.sc.frame_set(i+1)
                self.mats[i]=np.asarray([o.matrix_world[:] for o in objects])[:,:3]*cc.SCALE
                self.tcp[i]=np.asarray([o.matrix_world.translation[:] for o in tips])*cc.SCALE
            box=np.array([part.box for part in self.parts])
            corners=np.einsum('fpij,pkj->fpki',self.mats[:,:,:,:3],box)+self.mats[:,:,None,:,3]
            self.lo,self.hi=corners.min(2)-1.e-6,corners.max(2)+1.e-6
            self.person_cache={}
            self.shared={}
            self.x_delta=np.zeros((len(q),2))
            self.counts={kind:sum(part.kind==kind for part in self.parts) for kind in ('arm','tool','fixture')}
            if self.counts['arm']!=19 or self.counts['tool']!=29:raise ValueError(('Unexpected arm CAD',self.counts))
            order={'base_link':0,**{j[2]:i+1 for i,j in enumerate(p.NERO)},'flange':7}
            rank=[order.get(obj.name.split('NERO ')[-1],8) for obj in self.parts]
            moving=[j for j,part in enumerate(self.parts) if part.kind!='fixture']
            for j in moving:
                part=self.parts[j]
                corners=part.v[part.f]
                part.min_faces=corners.min(1)
                part.max_faces=corners.max(1)
            pairs=[(i,j) for i in moving for j in moving if i<j and
                   (self.parts[i].side!=self.parts[j].side or abs(rank[i]-rank[j])>=3)]
            self.first,self.second=np.asarray(pairs,dtype='i').T

        def set_pose(self,actual):
            if not np.array_equal(self.q,actual):raise ValueError('q changed while verifying')
            return np.zeros_like(track,dtype=float)

        def opposite_hits(self,i):
            # Include non-neighbouring links on the same arm. A fixed tool
            # assembly is one rigid unit, so its internal seams are excluded.
            lo,hi=self.lo[i],self.hi[i]
            a,b=self.first,self.second
            ids=np.where(((lo[a]<=hi[b])&(lo[b]<=hi[a])).all(1))[0]
            bad=[]
            for pair in ids:
                j,k=int(a[pair]),int(b[pair])
                if len(self.parts[j].f)>len(self.parts[k].f):j,k=k,j
                part=self.parts[j]
                M=self.mats[i,j]
                other=self.parts[k]
                N=self.mats[i,k]
                box=(other.box@N[:,:3].T+N[:,3]-M[:,3])@np.linalg.inv(M[:,:3]).T
                valid=((part.min_faces<=box.max(0)+1.e-6)&(part.max_faces>=box.min(0)-1.e-6)).all(1)
                if not valid.any():continue
                pts=part.v[part.f[valid]].reshape(-1,3)
                local=(pts@M[:,:3].T+M[:,3]-N[:,3])@np.linalg.inv(N[:,:3]).T
                if cc.tree(local,np.arange(len(local),dtype='i').reshape(-1,3)).overlap(other.bvh):
                    bad.append(['robot_robot',part.name,self.parts[k].name])
            return bad

    rig=Full()
    report=rig.check(file.stem,file,body)
    row=report['row']
    for field in ('size','vertical_shift_mm','max_X_shift_mm','max_track_delta_mm'):row.pop(field,None)
    row['body']=body.stem.removesuffix('_body')
    report['body_mesh']=str(body)
    report['CAD_parts']=rig.counts
    report['wall_offset_Y_mm']=wall_mm
    report['mount_extension_mm']=spacer_mm
    report['mount_thickness_mm']=12.+spacer_mm
    report['base_offset_Y_mm']=wall_mm-spacer_mm
    report['poses']=POSES
    report['pose_definition']='A wearer right, B wearer left. Each [pitch,lean] in degrees relative to its fixed tool basis.'
    report['scope']='All stored whole frames. Surface intersections without thickness. Self-cloth triangles sharing vertices, mounted neighbors, and links fewer than 3 joints apart are excluded. Local tool intersections are <=30 mm from the corresponding TCP. Distances are offsets, not penetration depths.'
    report['fk']=residual
    report['checked_frames']=list(range(1,len(q)+1))
    report['max_tcp_error_mm']=(np.linalg.norm(rig.tcp-track,axis=2)*1.e3).max(0).tolist()
    report['joint_limits_rad_s']=p.VMAX.tolist()
    s=np.abs(np.diff(q,axis=0))*fps
    report['joint_speed_rad_s']=np.radians(s[:,:,2:]).max(axis=0,initial=0).tolist()
    report['max_slide_speed_m_s']=(s[:,:,:2].max(axis=0,initial=0)*.001).tolist()
    report['speed_violation_frames']=(2+np.flatnonzero((np.radians(s[:,:,2:])>p.VMAX).any(axis=(1,2)))).tolist()
    report['slide_min_mm']=q[:,:,:2].min(0).tolist()
    report['slide_max_mm']=q[:,:,:2].max(0).tolist()
    report['overlaps']=[[i+1,entries] for i,entries in enumerate(next(iter(rig.person_cache.values()))[2]) if entries]
    if row['max_TCP_error_mm']>.01:raise ValueError('Blender TCP reconstruction mismatch')
    events={}
    for kind,ranges in report['intervals'].items():
        flags=np.zeros(len(q),dtype=int)
        for start,finish in ranges:flags[start-1:finish]=1
        events[kind]=flags
    with open(prefix+'_robot.csv','w',encoding='utf-8-sig',newline='') as f:
        writer=csv.writer(f)
        header=['TCP_X_mm','TCP_Y_mm','TCP_Z_mm','TCP误差_mm','滑台X_mm','滑台Z_mm']+['J%d_deg'%j for j in range(1,8)]
        writer.writerow(['帧','仿真秒']+[side+h for side in ('A右_','B左_') for h in header]+
                        ['A右_最远交点距TCP_mm','B左_最远交点距TCP_mm','关节超速']+[cc.HEAD[k] for k in events])
        for i in range(len(q)):
            record=[i+1,round(i/fps,8)]
            for k in range(2):
                v=rig.tcp[i,k]
                record.extend(np.round(np.r_[v*1.e3,np.linalg.norm(v-track[i,k])*1.e3,q[i,k]],8))
            record.extend(report['tool_max_mm_by_frame_A_B'][i])
            record.append(int(i+1 in report['speed_violation_frames']))
            writer.writerow(record+[flags[i] for flags in events.values()])
    cc.atomic_json(Path(prefix+'_robot.json'),report)
    return report


def run(file,code,reuse=False,occlusion=False,wall_mm=WALL_MM,spacer_mm=SPACER_MM):
    file=Path(file).resolve()
    with np.load(file) as a:track,fps=a['track'].astype(float),float(a['fps'])
    prefix=str(file.with_suffix(''))
    qfile=Path(prefix+'_q.npy')
    q=np.load(qfile) if reuse else plan(track,fps,wall_mm,spacer_mm)
    residual=validate(track,q,fps,wall_mm,spacer_mm)
    if not reuse:np.save(qfile,q)
    print(file.name,'body',code,'frames',len(q),'speed rad/s',
          np.abs(np.radians(np.diff(q[:,:,2:],axis=0))*fps).max((0,2),initial=0).round(3),
          'fraction of joint limit',[round(r['peak_fraction_of_joint_speed_limit'],4) for r in residual],flush=True)
    if occlusion:
        geo=occluders(q,fps,wall_mm,spacer_mm)
        np.savez(prefix+'_occlusion.npz',local=geo.local,tri=geo.tri,names=np.asarray(geo.names),
                 offsets=geo.start,transforms=geo.transforms,fps=fps)
    if 'bpy' in sys.modules:
        body=patient(code)
        if not body.is_file():raise FileNotFoundError(body)
        report=audit(file,body,q,track,fps,residual,wall_mm,spacer_mm)
        print('Nonlocal frames',report['row']['geometry_issues'],'joint speed violations',report['speed_violation_frames'],flush=True)
    return q


if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('file',type=Path)
    parser.add_argument('code',help='Body such as A1, A2, or a custom path to its .npz')
    parser.add_argument('--reuse',action='store_true',help='Verify the supplied <file>_q.npy instead of replanning it')
    parser.add_argument('--occlusion',action='store_true',help='Also export the convex optical geometry')
    parser.add_argument('--wall-mm',type=float,default=WALL_MM,help='Entire mounting structure offset along world +Y (default 55 mm)')
    parser.add_argument('--spacer-mm',type=float,default=SPACER_MM,help='Added thickness on top of the 12 mm base plate (default 25 mm)')
    args=parser.parse_args(sys.argv[sys.argv.index('--')+1:] if 'bpy' in sys.modules else None)
    run(**vars(args))


