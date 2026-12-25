"""NERO dual slide + 7R planning in metres, and mesh-level verification in Blender.

External Python: python robot_pair.py trial.npz --poses "[[-16,-54,0.41,-44],[4,57,-0.41,-18]]"
Blender: blender -b --factory-startup --python-exit-code 1 --python robot_pair.py -- trial.npz --step 1
The input 'track' is N x 2 x 3 in world metres. The first arm is the patient's right.
Poses contain pitch and lean in degrees, signed span in metres, and optionally pitch while
passing behind the hand. With changing pitch, translate the grasp patch by the TCP only.
"""
from pathlib import Path
import sys, csv, json, argparse
import numpy as np
ROOT=Path(__file__).resolve().parents[1]
for d in ('src','placket','gown_lab','blender_lab'):
    path=str(ROOT/d)
    if path not in sys.path:sys.path.append(path)
from xml.etree import ElementTree as ET
from model import fk,rotation,NERO,ARM
from poses import solve
TCP=np.array([[-.072811,-.027990,.146177],[0,0,.144800]])
MOUNT=np.array([[-.066,-.027,.124],[0,0,.144]])
BASIS=np.array([[[0,-1,0],[-1,0,0],[0,0,-1]],np.diag([-1,1,-1])])
PLAT=json.loads((ROOT/'platform.json').read_text())
XMAX=PLAT['x_travel_mm']*.0005
ZMIN=PLAT['min_height_mm']*.001
ZMAX=ZMIN+PLAT['z_travel_mm']*.001
LO,HI=np.array([j[-1] for j in NERO]).T
LIMITS={j.get('name'):float(j.find('limit').get('velocity'))
        for j in ET.parse(ARM/'urdf/nero_description.urdf').findall('joint')
        if j.get('type')=='revolute'}
VMAX=np.array([LIMITS[j[0]] for j in NERO])
DEFAULT=[[-16,-54,.41,-44],[4,57,-.41,-18]]
def pose_matrix(k,tilt,lean):
    return (rotation([0,1,0],np.radians(lean))@rotation([1,0,0],np.radians(tilt)))[:3,:3]@BASIS[k]
def fk_tcp(k,q):
    T=fk(np.radians(q[2:]))['flange']
    return T[:3,:3]@TCP[k]+T[:3,3]+[q[0]*.001,-.28,q[1]*.001]
def step_ik(k,pt,R,sid,angles,base_z=None):
    """Same five task coordinates as poses.solve, using the geometric Jacobian."""
    q=angles.copy()
    lower=LO+.0008;upper=HI-.0008
    target=pt-R@(TCP[k]-MOUNT[k])
    for iteration in range(56):
        chain=fk(q)
        tip=chain['flange']
        xyz=tip[:3,3]+tip[:3,:3]@MOUNT[k]+[0,-.28,0]
        w=np.cross(tip[:3,:3].T,R.T).sum(0)*.5
        dims=[1]
        ordered={1:target[1]}
        if sid is not None:
            dims.insert(0,0)
            ordered[0]=sid
        if base_z is not None:
            dims.append(2)
            ordered[2]=target[2]-base_z
        r=np.r_[w,[3*(ordered[j]-xyz[j]) for j in dims]]
        if np.linalg.norm(r)<1e-9:
            return np.r_[(target-xyz)[[0,2]]*1e3,np.degrees(q)]
        transforms=np.asarray(list(chain.values())[:-1])
        axis=transforms[:,:3,2]
        J=np.vstack((axis.T,3*np.cross(axis,xyz-transforms[:,:3,3]).T[dims]))
        active=np.ones(7,dtype=bool)
        for j in range(7):
            K=J[:,active]
            dq=np.zeros(7)
            dq[active]=K.T@np.linalg.solve(K@K.T+np.eye(len(r))*.00002,r)
            block=((q<lower+1e-7)&(dq<0))|((q>upper-1e-7)&(dq>0))
            if not block.any():break
            active &= ~block
        if np.linalg.norm(dq)<1e-10:break
        q=np.clip(q+dq/max(1.,np.linalg.norm(dq)/.09),lower,upper)
    raise ValueError(('IK',k,pt.round(4),np.linalg.norm(r),np.degrees(q).round(2)))
def arm_plan(k,path,cfg):
    pitch,lean,span=cfg[:3]
    def smooth(u):
        t=np.clip(u,0.,1.)
        return t*t*(3-2*t)
    sol=[]
    def desired_span(p):
        cap=XMAX-.004-abs(p[0]-(R@(TCP[k]-MOUNT[k]))[0])
        return np.sign(span)*min(abs(span),cap)
    seeds={}
    for i,p in enumerate(path):
        tilt=pitch
        if len(cfg)>3:
            # When passing the fingers from behind, keep the bulky tool housing to the rear.
            w=smooth((1.45-p[2])/.4)*smooth((p[2]-.53)/.20)*smooth((p[1]+.65)/.21)*smooth((-.255-p[1])/.11)
            tilt+=(cfg[3]-pitch)*w
        R=pose_matrix(k,tilt,lean)
        sid=desired_span(p)
        key=tuple(np.round(p,10))
        if key in seeds:
            prev=seeds[key]
            row=sol[prev].copy()
            row[:2]+=(p-path[prev])[[0,2]]*1e3
        else:
            if i==0:
                target=p-R@(TCP[k]-MOUNT[k])
                err,j=solve(k+1,-1000*target[1],tilt,lean,sid)
                if err>1e-4:raise RuntimeError(('Initial pose unreachable',k,err,j))
                angles=np.radians(j[2:])
            else: angles=np.radians(sol[-1][2:])
            row=step_ik(k,p,R,sid,angles)
            cap=np.clip(row[1]*.001,ZMIN+.008,ZMAX-.008)
            if abs(cap-row[1]*.001)>1e-9:
                try:
                    row=step_ik(k,p,R,sid,angles,cap)
                except ValueError:
                    row=step_ik(k,p,R,None,angles,cap)
            seeds[key]=i
        if abs(row[0])>XMAX*1e3 or row[1]<ZMIN*1e3 or row[1]>ZMAX*1e3:
            raise RuntimeError(('Slide limit',k,i+1,row[:2].round(1)))
        sol.append(row)
    q=np.asarray(sol)
    err=np.linalg.norm(np.array([fk_tcp(k,row) for row in q])-path,axis=1)
    jump=np.max(abs(np.diff(q[:,2:],axis=0)),initial=0)
    print('NERO','AB'[k],cfg,'X/Z mm',q[:,:2].min(0).round(2),q[:,:2].max(0).round(2),
          'max TCP mm',round(err.max()*1e3,7),'largest joint step deg',round(jump,3),flush=True)
    if err.max()>.00001 or (np.radians(q[:,2:])<LO).any() or (np.radians(q[:,2:])>HI).any():raise RuntimeError('FK validation failed')
    return q
def plan(track,options=None):
    track=np.asarray(track,dtype=float)
    if track.ndim!=3 or track.shape[1:]!=(2,3) or not np.isfinite(track).all():raise ValueError('Invalid track')
    return np.stack([arm_plan(k,track[:,k],(options or DEFAULT)[k]) for k in range(2)],axis=1)
def build_robots(q,track,scale):
    """Add only the two robots and the platform. Return their TCP empties and mount."""
    import bpy,rigs,fabric
    from mathutils import Matrix
    track=np.asarray(track);q=np.asarray(q)
    n=len(q);sc=bpy.context.scene
    assert q.shape==(n,2,9) and track.shape==(n,2,3) and scale>0
    sc.frame_start=1;sc.frame_end=n;sc.frame_set(1)
    fabric.times=rigs.times=np.arange(1,n+1,dtype=float)
    rigs.end=n;rigs.ctrl['q']=q;rigs.ctrl['path']=track
    prev=set(sc.objects)
    rigs.stls.clear()
    rigs.wall()
    tips=[rigs.build_arm(k) for k in range(2)]
    mount=rigs.empty(next(o.users_collection[0] for o in sc.objects if o not in prev and o.name.startswith('墙面')),'安装坐标系')
    mount.matrix_basis=Matrix.Scale(1/scale,4)
    for ob in list(sc.objects):
        if ob not in prev and ob!=mount and ob.parent is None:
            ob.parent=mount
            ob.matrix_parent_inverse=Matrix.Identity(4)
    for k,tip in enumerate(tips):
        tip.name='AB'[k]+'  |  门襟抓点'
        tip.location=TCP[k].tolist()
    sc.frame_set(1)
    return tips,mount
def rawmesh(obj):
    me=obj.data
    v=np.empty((len(me.vertices),3),np.float32);me.vertices.foreach_get('co',v.ravel())
    t=np.empty((len(me.loop_triangles),3),np.int32);me.loop_triangles.foreach_get('vertices',t.ravel())
    f=v[t]
    return v,t,f.min(axis=1),f.max(axis=1),np.array(obj.bound_box,dtype=np.float64)
def boxcorners(lo,hi):
    return np.array([[x,y,z] for x in (lo[0],hi[0]) for y in (lo[1],hi[1]) for z in (lo[2],hi[2])])
def robot_audit(q,track,scale=.033,step=1,patient=None):
    """Check visible robot meshes against the collision body, rails, wall and opposite arm.

    Also test separated links of each arm (at least three URDF links apart).
    Rigidly assembled tool components are one unit in this last check.
    """
    import bpy
    from mathutils.bvhtree import BVHTree as BV
    bpy.ops.wm.read_factory_settings(use_empty=True)
    sc=bpy.context.scene
    tips,mount=build_robots(q,track,scale)
    if patient is None:patient=ROOT/'standing_lab'/'patient.npz'
    with np.load(patient) as data:v,t=data['v'],data['tri']
    body=BV.FromPolygons(v.tolist(),t.tolist(),all_triangles=True)
    bmin,bmax=v.min(0),v.max(0)
    vf=v[t];blo,bhi=vf.min(1),vf.max(1)
    parts={o:rawmesh(o) for o in sc.objects if o.type=='MESH' and o.name[:1] in ('A','B')
           and any(a in o.name for a in ('NERO','AP ','Jaw','夹爪','转接环'))}
    assert len(parts)>=40
    hardware=list(parts)
    rails={o:rawmesh(o) for o in sc.objects if o.type=='MESH' and o not in parts
           and not o.name.startswith(('墙面','地坪','踢脚线','刻度')) and '刻度' not in o.name}
    parts.update(rails)
    order={'base_link':0,**{j[2]:i+1 for i,j in enumerate(NERO)},'flange':7}
    rank={o:order.get(o.name.split('NERO ')[-1],8) for o in hardware}
    def bounds(o):
        A=np.array(o.matrix_world)[:3]*scale
        R=A[:,:3];p=A[:,3]
        P=parts[o][-1]@R.T+p
        return R,p,P.min(0),P.max(0)
    def intersects(a,b,c,d):
        return not ((a>d).any() or (c>b).any())
    def tree(o,R,p,lo,hi):
        v,t,ll,hh,box=parts[o]
        if lo is not None:
            X=(boxcorners(lo,hi)-p)@np.linalg.inv(R).T
            a=X.min(0)-1.e-6;b=X.max(0)+1.e-6
            keep=np.ones(len(t),bool)
            for i in range(3):
                keep &= (hh[:,i]>=a[i])&(ll[:,i]<=b[i])
            t=t[keep]
            if not len(t):return None
            if t.size<len(v):
                # Keep only triangle vertices in the overlap box.
                v=v[t.ravel()]
                t=np.arange(t.size,dtype=np.int32).reshape(-1,3)
        return BV.FromPolygons((v@R.T+p).tolist(),t.tolist(),all_triangles=True)
    def check_pair(first,second,bad):
        o,R,p,lo,hi=first
        u,M,b,lb,ub=second
        if not intersects(lo,hi,lb,ub):return
        a=tree(o,R,p,lb,ub)
        if a is None:return
        c=tree(u,M,b,lo,hi)
        if c is not None and c.overlap(a):bad.append([o.name,u.name])
    hits=[];peak=np.zeros(2);tcp_positions=[];cache={}
    ids=sorted(set(range(0,len(q),step))|{len(q)-1})
    for j in ids:
        sc.frame_set(j+1)
        position=np.array([tip.matrix_world.translation[:] for tip in tips])*scale
        error=np.linalg.norm(position-track[j],axis=1)*1.e3
        tcp_positions.append(position)
        peak=np.maximum(peak,error)
        # The collision body is static. Reuse a previous test only if every world
        # matrix matches bit-for-bit, including every gripper component and rail.
        snapshot=np.array([o.matrix_world[:] for o in parts],dtype='f').tobytes()
        if snapshot in cache:
            bad=cache[snapshot]
            if bad:hits.append([int(j+1),bad])
            continue
        bot=[[],[]];bad=[]
        hardware_rails=[(o,*bounds(o)) for o in rails]
        for o in hardware:
            R,p,lo,hi=bounds(o)
            if hi[1]>.0001:bad.append([o.name,'wall'])
            unit=(o,R,p,lo,hi)
            side=bot[int(o.name[0]=='B')]
            if hi[1]>-.280 and rank[o]>0:
                for rail in hardware_rails:check_pair(unit,rail,bad)
            for other in side:
                if abs(rank[o]-rank[other[0]])>=3:check_pair(unit,other,bad)
            side.append(unit)
            if not intersects(lo,hi,bmin,bmax):continue
            qmask=np.ones(len(t),bool)
            for i in range(3): qmask&=(bhi[:,i]>=lo[i])&(blo[:,i]<=hi[i])
            if not qmask.any():continue
            a=tree(o,R,p,blo[qmask].min(0),bhi[qmask].max(0))
            if a is not None and a.overlap(body):bad.append([o.name,'patient'])
        for unit in bot[0]:
            for other in bot[1]:check_pair(unit,other,bad)
        cache[snapshot]=bad
        if bad:hits.append([int(j+1),bad])
    print('Checked',len(ids),'frames',len(hardware),'parts and',len(rails),'rail parts, maximum TCP error mm',peak,'overlap frames',len(hits),hits[:2],flush=True)
    return {'checked_frames':[int(x)+1 for x in ids],'parts':len(hardware),'rails':len(rails),'distinct_robot_states':len(cache),'max_tcp_error_mm':peak.tolist(),
            'overlaps':hits,'tcp_m':np.asarray(tcp_positions).tolist(),
            'max_joint_step_deg':float(np.max(abs(np.diff(q[:,:,2:],axis=0)),initial=0)),
            'slide_min_mm':q[:,:,:2].min(0).tolist(),'slide_max_mm':q[:,:,:2].max(0).tolist()}
def save_report(name,report,track,q,fps):
    """Expose measured tool coordinates separately from the cloth-vertex records."""
    tcp=np.array(report.pop('tcp_m'))
    speed=np.abs(np.diff(q,axis=0))*fps
    joint_speeds=np.radians(speed[:,:,2:])
    peak=joint_speeds.max(0,initial=0)
    report.update({'fps':fps,'joint_limits_rad_s':VMAX.tolist(),
                   'tcp_track_exactly_retraced':bool(np.array_equal(track,track[::-1])),
                   'joint_and_slide_exactly_retraced':bool(np.array_equal(q,q[::-1])),
                   'joint_speed_rad_s':peak.tolist(),
                   'max_slide_speed_m_s':(speed[:,:,:2].max(0,initial=0)*.001).tolist(),
                   'speed_violation_frames':(np.where((joint_speeds>VMAX).any((1,2)))[0]+2).tolist()})
    print('Peak joint velocities rad/s',peak.max(1).round(4),'frames exceeding URDF velocities',len(report['speed_violation_frames']),flush=True)
    collisions={row[0] for row in report['overlaps']}
    with open(str(name)+'_robot.csv','w',encoding='utf-8-sig',newline='') as file:
        writer=csv.writer(file)
        keys=['TCP_X_mm','TCP_Y_mm','TCP_Z_mm','TCP误差_mm','滑台X_mm','滑台Z_mm']+['J%d_deg'%j for j in range(1,8)]
        writer.writerow(['帧','仿真秒']+[side+key for side in ['A右_','B左_'] for key in keys]+['检测到机器人碰撞'])
        for h,i in enumerate(report['checked_frames']):
            row=[i,round((i-1)/fps,7)]
            for k in range(2):
                pos=tcp[h,k]
                row.extend(np.round(np.r_[pos*1e3,np.linalg.norm(pos-track[i-1,k])*1e3,q[i-1,k]],7))
            writer.writerow(row+[int(i in collisions)])
    Path(str(name)+'_robot.json').write_text(json.dumps(report,indent=2,ensure_ascii=False),encoding='utf8')
def main():
    parser=argparse.ArgumentParser(description=__doc__,formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument('input',type=Path,help='NPZ containing track (N,2,3) in metres')
    parser.add_argument('--poses',type=json.loads,help='list of two wrist pose settings (JSON)')
    parser.add_argument('--step',type=int,default=1,help='Blender collision sample interval, default every frame')
    parser.add_argument('--patient',type=Path,help='static patient NPZ with v in metres and tri')
    parser.add_argument('--scale',type=float,default=.033,help='metres per Blender unit')
    parser.add_argument('--name',type=Path,help='optional output file prefix, use in both calls')
    blender='bpy' in sys.modules
    a=parser.parse_args(sys.argv[sys.argv.index('--')+1:] if blender else None)
    if a.step<1 or a.scale<=0:parser.error('step and scale must be positive')
    src=a.input.resolve()
    with np.load(src) as data:
        track=data['track'].astype(float)
        cfg=src.with_name(src.stem.removesuffix('_goal')+'.json')
        fps=float(data['fps']) if 'fps' in data else (float(json.loads(cfg.read_text(encoding='utf8')).get('fps',24)) if cfg.is_file() else 24.)
    name=a.name or src.with_suffix('')
    qp=Path(str(name)+'_q.npy')
    if blender:
        q=np.load(qp)
        report=robot_audit(q,track,a.scale,a.step,a.patient)
        save_report(name,report,track,q,fps)
    else:
        np.save(qp,plan(track,a.poses))
if __name__=='__main__':main()
