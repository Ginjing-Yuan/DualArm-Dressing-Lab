"""Whole-frame checks of batch18. No scene edits, IK solve or interpolation.

  blender -b --factory-startup -t 2 --python-exit-code 1 --python batch18/collision_check.py -- --watch 900 --baseline
  blender -b --factory-startup -t 2 --python-exit-code 1 --python batch18/collision_check.py -- AS AM AL
  blender -b --factory-startup -t 2 --python-exit-code 1 --python batch18/collision_check.py -- --directory view --watch 900 --resume

The 200 Twill120 robot frames are evaluated once. Static person checks are reused
only for the same body. Each garment frame gets its own BVH. A tool intersection
is local at <=30 mm from its own TCP. The distance is not penetration depth.
"""
from pathlib import Path
import argparse
import csv
import json
import sys
import time
import zipfile
import bpy
import numpy as np
from mathutils.bvhtree import BVHTree as BV

sys.dont_write_bytecode = True
BASE = Path(__file__).resolve().parent
D = BASE
ROOT = BASE.parent
REF = ROOT/'wrist'
sys.path.insert(0,str(ROOT/'roundtrip'))
import robot_pair
from tool_check import intersection_points,mesh_data

SCALE = .033
CASES = [letter+size for letter in 'ABCDEF' for size in 'SML']
HEAD = {
    'case':'案例','body':'体型','size':'尺码','frames':'整帧数','duration_s':'时长_s',
    'cloth_person':'人衣相交帧','cloth_self':'衣片自交帧','robot_person':'机械臂或工具碰人帧',
    'fixture_person':'机架碰人帧','robot_robot':'双臂或非相邻连杆交面帧','robot_fixture':'机械臂或工具碰机架帧',
    'arm_cloth':'臂体碰衣帧','fixture_cloth':'墙地或机架碰衣帧',
    'local':'工具局部交面帧_不超过30mm','remote':'工具远端交面帧_超过30mm','beyond50':'工具超过50mm交面帧',
    'A_local':'A右局部帧','A_remote':'A右远端帧','A_max_mm':'A右最远交点距TCP_mm',
    'B_local':'B左局部帧','B_remote':'B左远端帧','B_max_mm':'B左最远交点距TCP_mm',
    'first_remote':'首个远端交面帧','max_TCP_error_mm':'跟踪最大误差_mm',
    'vertical_shift_mm':'双臂升降平移_mm','max_X_shift_mm':'相对原横滑台最大变化_mm','max_track_delta_mm':'相对滑台平移后Twill120最大差_mm','max_grip_error_mm':'衣片抓点中心相对TCP最大差_mm',
    'min_X_margin_mm':'X滑台最小行程余量_mm',
    'min_Z_margin_mm':'Z滑台最小行程余量_mm',
    'max_joint_speed_rad_s':'最大关节速率_rad_s','speed_violations':'关节超速帧','geometry_issues':'非局部交面涉及帧数'
}


def tree(v,t):
    return BV.FromPolygons(v.tolist(),t.tolist(),all_triangles=True)


def atomic_json(file,obj):
    tmp = file.with_suffix(file.suffix+'.tmp')
    tmp.write_text(json.dumps(obj,ensure_ascii=False,allow_nan=False,indent=2),encoding='utf8')
    tmp.replace(file)


def spans(seq):
    answer = []
    for i in sorted(seq):
        if answer and answer[-1][1]+1==i:answer[-1][1]=i
        else:answer.append([i,i])
    return answer


class Surface:
    def __init__(self,v,t):
        self.corners = v[t]
        self.lo,self.hi = self.corners.min(1),self.corners.max(1)
        self.mn,self.mx = self.lo.min(0),self.hi.max(0)

    def hits(self,obj,mat,lower,upper):
        """Test world-space triangles in the CAD part's local coordinate system."""
        keep = np.ones(len(self.lo),dtype=bool)
        for axis in range(3):
            keep &= (self.lo[:,axis]<=upper[axis]) & (self.hi[:,axis]>=lower[axis])
        ids = np.flatnonzero(keep)
        if not len(ids):return None
        R,p = mat[:,:3],mat[:,3]
        local = (self.corners[ids].reshape(-1,3)-p)@np.linalg.inv(R).T
        h = tree(local,np.arange(len(local),dtype='i').reshape(-1,3)).overlap(obj.bvh)
        if not h:return None
        left,right = np.asarray(h,dtype=int).T
        return ids[left],right


class Part:
    def __init__(self,o,graph):
        self.name = o.name
        self.side = int(o.name.startswith('B'))
        parent = o.parent
        self.on_slide = False
        while parent is not None:
            if parent.name.endswith('  |  Z'):
                self.on_slide = True
                break
            parent = parent.parent
        self.kind = ('tool' if any(x in o.name for x in ('AP ','Jaw ','夹爪')) else
                     'arm' if 'NERO' in o.name or '转接环' in o.name else 'fixture')
        ev = o.evaluated_get(graph)
        self.v,self.f = mesh_data(ev.data)
        self.box = np.asarray(ev.bound_box)
        self.bvh = tree(self.v,self.f)


class Replay:
    def __init__(self):
        self.q = np.load(REF/'Twill120_q.npy')
        with np.load(REF/'Twill120.npz') as a:
            self.track = a['track'].astype(float)
            self.fps = float(a['fps'])
        self.stereo = json.loads((REF/'Twill120_stereo.json').read_text(encoding='utf8'))
        if abs(self.stereo['baseline_m']-.120)>1.e-8:raise ValueError('Expected a 120 mm baseline')
        # Existing robot checker tests all nonadjacent links, both arms and rails.
        # Its nominal person results are intentionally discarded and replaced
        # below by tests against the subject-specific surface.
        shared = robot_pair.robot_audit(self.q,self.track,SCALE,1)
        self.shared = {}
        for i,pairs in shared['overlaps']:
            for name,other in pairs:
                if other=='patient':continue
                tag = ('robot_robot' if any(x in other for x in ('AP ','Jaw ','夹爪','NERO','转接环'))
                       else 'robot_fixture')
                if tag=='robot_robot':self.shared.setdefault(i,[]).append([tag,name,other])
        self.tcp = np.array(shared['tcp_m'])
        self.sc = bpy.context.scene
        self.sc.frame_set(1)
        graph = bpy.context.evaluated_depsgraph_get()
        objects = [o for o in self.sc.objects if o.type=='MESH']
        self.parts = [Part(o,graph) for o in objects]
        self.mats = np.empty((len(self.q),len(objects),3,4))
        for i in range(len(self.q)):
            self.sc.frame_set(i+1)
            self.mats[i] = np.array([o.matrix_world[:] for o in objects])[:,:3]*SCALE
        box = np.array([p.box for p in self.parts])
        full = np.einsum('fpij,pkj->fpki',self.mats[:,:,:,:3],box)+self.mats[:,:,None,:,3]
        self.lo,self.hi = full.min(2)-1.e-6,full.max(2)+1.e-6
        self.original = (self.mats,self.lo,self.hi,self.tcp)
        self.moving = np.array([p.on_slide for p in self.parts])
        self.column = [np.array([p.name.startswith(c+'  |  ') for p in self.parts]) for c in 'AB']
        assert all(p.on_slide for p in self.parts if p.kind in ('arm','tool'))
        self.person_cache = {}
        self.collision_parts = {kind:sum(part.kind==kind for part in self.parts) for kind in ('arm','tool','fixture')}
        print('Replay ready',self.collision_parts,'frames',len(self.q),flush=True)

    def query(self,i,surface):
        lo,hi = self.lo[i],self.hi[i]
        for j in np.flatnonzero(((lo<=surface.mx)&(hi>=surface.mn)).all(1)):
            part = self.parts[j]
            mat = self.mats[i,j]
            h = surface.hits(part,mat,lo[j],hi[j])
            if h is not None:yield part,mat,h

    def set_pose(self,q):
        """Apply X changes to the whole column and Z changes to its carriage only."""
        if q.shape!=(len(q),2,9) or not np.isfinite(q).all():raise ValueError('invalid q')
        delta = q.astype(float)-self.q[:len(q)]
        shift = float(delta[0,0,1])
        delta[:,:,1] -= shift
        if np.max(np.abs(delta[:,:,1:]))>.00025:
            raise ValueError(('expected fixed arm angles and common Z slide offset',np.max(np.abs(delta[:,:,1:]))))
        self.mats,self.lo,self.hi,self.tcp = [v.copy() for v in self.original]
        self.mats[:,self.moving,2,3]+=shift*.001
        self.lo[:,self.moving,2]+=shift*.001
        self.hi[:,self.moving,2]+=shift*.001
        self.tcp[:,:,2]+=shift*.001
        delta[:,:,1]=shift
        move = np.zeros_like(self.tcp[:len(q)])
        move[:,:,[0,2]] = delta[:,:,:2]*.001
        for k,mask in enumerate(self.column):
            self.mats[:len(q),mask,0,3]+=move[:,k:k+1,0]
            self.lo[:len(q),mask,0]+=move[:,k:k+1,0]
            self.hi[:len(q),mask,0]+=move[:,k:k+1,0]
        self.tcp[:len(q),:,0]+=move[:,:,0]
        self.x_delta=delta[:,:,0]
        return move

    def opposite_hits(self,i):
        if abs(self.x_delta[i,0]-self.x_delta[i,1])<1.e-7:return []
        aa,bb = map(np.flatnonzero,self.column)
        if self.hi[i,aa,0].max()<self.lo[i,bb,0].min():return []
        out = []
        for j in aa:
            a,b = self.lo[i,j],self.hi[i,j]
            for k in bb[((self.lo[i,bb]<=b)&(self.hi[i,bb]>=a)).all(1)]:
                part = self.parts[j]
                T = self.mats[i,j]
                surf = Surface(part.v@T[:,:3].T+T[:,3],part.f)
                if surf.hits(self.parts[k],self.mats[i,k],self.lo[i,k],self.hi[i,k]) is not None:
                    out.append(['robot_robot',part.name,self.parts[k].name])
        return out

    def fixture_hits(self,i):
        out = []
        # All mounting hardware below the Z carriage has the same shift as
        # the arm. Exclude the intentional fixed base-to-plate interface.
        fixed = [j for j,p in enumerate(self.parts) if p.kind=='fixture']
        for k,obj in enumerate(self.parts):
            if obj.kind=='fixture' or 'NERO base_link' in obj.name:continue
            a,b = self.lo[i,k],self.hi[i,k]
            candidates = ((self.lo[i,fixed]<=b)&(self.hi[i,fixed]>=a)).all(1)
            for j in np.asarray(fixed)[candidates]:
                support = self.parts[j]
                T = self.mats[i,j]
                surface = Surface(support.v@T[:,:3].T+T[:,3],support.f)
                if surface.hits(obj,self.mats[i,k],a,b) is not None:
                    out.append(['robot_fixture',obj.name,support.name])
        return out

    def body(self,path,n,shift):
        key = (path,path.stat().st_mtime_ns,shift)
        if key not in self.person_cache:
            with np.load(path) as a:v,t = a['v'],a['tri']
            self.person_cache[key] = (tree(v,t),Surface(v,t),[])
        bvh,surf,rows = self.person_cache[key]
        for i in range(len(rows),n):
            bad = self.fixture_hits(i)+self.opposite_hits(i)
            for part,_,h in self.query(i,surf):
                bad.append(['fixture_person' if part.kind=='fixture' else 'robot_person',part.name,len(h[0])])
            rows.append(bad)
        return bvh,rows

    def check(self,name,src,body):
        tic = time.perf_counter()
        with np.load(src) as a:
            V = a['v']
            tri = a['turn_tri']
            grip = a['g']
            track = a['track'].astype(float)
            fps = float(a['fps'])
        n = len(V)
        if n>len(self.q) or n==0 or track.shape!=(n,2,3) or not np.isfinite(V).all():raise ValueError(('Bad clip',name,n))
        if abs(fps-self.fps)>1.e-5:raise ValueError(('Frame rate differs',name,fps))
        qpath = src.with_name(src.stem+'_q.npy')
        q = np.load(qpath)
        if len(q)!=n:raise ValueError(('q length differs',name,n,len(q)))
        move = self.set_pose(q)
        shift = float(move[0,0,2]*1000)
        delta = np.linalg.norm(track-self.track[:n]-move,axis=2)*1.e3
        tcp_err = np.linalg.norm(self.tcp[:n]-track,axis=2)*1.e3
        grip_err = np.linalg.norm(V[:,grip].mean(2)-self.tcp[:n],axis=2)*1.e3
        speeds = np.abs(np.radians(np.diff(q[:,:,2:],axis=0)))*fps
        over = (speeds>robot_pair.VMAX).any((1,2))
        body_tree,person_rows = self.body(body,n,(shift,move[:,:,0].astype('f').tobytes().rstrip(b'\x00')))
        triangles = tri.tolist()
        rings = list(map(frozenset,triangles))
        events = {k:set() for k in ('cloth_person','cloth_self','robot_person','fixture_person',
                  'robot_robot','robot_fixture','fixture_cloth','arm_cloth','local','remote','beyond50',
                  'A_local','A_remote','B_local','B_remote')}
        first = {}
        maximum = {'A':{'mm':0.},'B':{'mm':0.}}
        pair_peaks = {'cloth_self':0,'cloth_person':0}
        tool_history = []
        fallback = 0
        for i,v in enumerate(V):
            frame = i+1
            def add(label,details=None):
                events[label].add(frame)
                if details and label not in first:first[label]={'frame':frame,'example':details}
            for label,*data in [*self.shared.get(frame,[]),*person_rows[i]]:
                add(label,data)
            garment = BV.FromPolygons(v.tolist(),triangles,all_triangles=True)
            pairs = garment.overlap(body_tree)
            if pairs:
                add('cloth_person',pairs[0])
                pair_peaks['cloth_person'] = max(pair_peaks['cloth_person'],len(pairs))
            sp = [(a,b) for a,b in garment.overlap(garment) if a<b and rings[a].isdisjoint(rings[b])]
            if sp:
                add('cloth_self',sp[0])
                pair_peaks['cloth_self'] = max(pair_peaks['cloth_self'],len(sp))
            surf = Surface(v.astype(float),tri)
            offsets = [0.,0.]
            for part,mat,(cloth,robot) in self.query(i,surf):
                if part.kind!='tool':
                    add(part.kind+'_cloth',[part.name,int(cloth[0])])
                    continue
                k = part.side
                side = 'AB'[k]
                a = surf.corners[cloth]
                b = part.v[part.f[robot]]@mat[:,:3].T+mat[:,3]
                idx,pts,uncertain = intersection_points(a,b)
                fallback += int(uncertain)
                r = np.linalg.norm(pts-self.tcp[i,k],axis=1)*1000
                j = int(np.argmax(r))
                mx = float(r[j])
                offsets[k] = max(offsets[k],mx)
                if mx>maximum[side]['mm']:
                    maximum[side] = {'mm':mx,'frame':frame,'part':part.name,'cloth_triangle':int(cloth[idx[j]]),
                                     'xyz_mm':(pts[j]*1000).tolist()}
                if r.min()<=30.:
                    add('local')
                    add(side+'_local')
                if mx>30.:
                    add('remote',[part.name,int(cloth[idx[j]])])
                    add(side+'_remote')
                if mx>50.:add('beyond50')
            tool_history.append(offsets)
        issues = set().union(*(v for k,v in events.items() if not k.endswith('local')))
        row = dict(case=name,body=name[0],size=name[1:] if name!='Twill120' else 'reference',
                   frames=n,duration_s=(n-1)/fps,max_TCP_error_mm=float(tcp_err.max()),
                   vertical_shift_mm=shift,max_X_shift_mm=float(abs(self.x_delta).max()),
                   min_X_margin_mm=float(robot_pair.XMAX*1000-abs(q[:,:,0]).max()),
                   max_track_delta_mm=float(delta.max()),max_grip_error_mm=float(grip_err.max()),
                   min_Z_margin_mm=float(min(q[:,:,1].min()-robot_pair.ZMIN*1000,robot_pair.ZMAX*1000-q[:,:,1].max())),
                   max_joint_speed_rad_s=float(speeds.max(initial=0)),speed_violations=int(over.sum()),
                   geometry_issues=len(issues),first_remote=min(events['remote'],default=None),
                   A_max_mm=maximum['A']['mm'],B_max_mm=maximum['B']['mm'])
        row.update({k:len(v) for k,v in events.items()})
        print(name,'frames',n,'cloth-person/self',row['cloth_person'],row['cloth_self'],
              'robot-person/fixture',row['robot_person'],row['robot_fixture'],
              'max tool mm',np.round([row['A_max_mm'],row['B_max_mm']],3),'remote',row['remote'],
              'nominal delta mm',round(float(delta.max()),5),'seconds',round(time.perf_counter()-tic,1),flush=True)
        return {'row':row,'input':src.name,'q':qpath.name,'body_mesh':body.name if body.parent==D else '../'+body.name,'fps':fps,'first':first,
                'intervals':{k:spans(v) for k,v in events.items()},'max_pairs':pair_peaks,'max_tool':maximum,
                'coplanar_or_degenerate_fallback_pairs':fallback,'tool_max_mm_by_frame_A_B':tool_history}


def save(records,rig):
    ordered = {name:records[name] for name in CASES if name in records}
    obj = {'checked':len(ordered),'expected':len(CASES),'pending':[n for n in CASES if n not in ordered],
           'reference':'Each case q is checked against wrist/Twill120_q.npy. X slide offsets move each column. The common vertical offset moves the Z carriages and their descendants only.','stereo_baseline_mm':rig.stereo['baseline_m']*1000,
           'CAD_parts':rig.collision_parts,'indexing':'Frames and inclusive intervals start at 1. Triangles start at 0.',
           'scope':'All stored whole frames. Discrete triangle surface tests without temporal interpolation or thickness. Cloth self-test excludes pairs sharing a vertex. Nominal replay uses both NERO arms, ROH-AP002 and AGX. Common robot checker tests opposite arms and same-arm links at least three joints apart.',
           'tools':'At least one surface intersection endpoint within 30 mm of the assigned TCP counts as local. At least one farther endpoint counts as remote. Both may occur in one frame. A is wearer right. B is wearer left. Distances are offsets, not penetration depths. Coplanar fallback uses the centroid of the smaller triangle.',
           'geometry_issues':'Union of nonlocal tool, cloth self, person, fixture and arm collision frames. Local tool intersections alone are omitted. A zero count does not prove grasp or dressing success.',
           'rows':[r['row'] for r in ordered.values()],'cases':ordered}
    atomic_json(D/'collisions.json',obj)
    tmp = D/'collisions.csv.tmp'
    with tmp.open('w',newline='',encoding='utf-8-sig') as fp:
        out = csv.writer(fp)
        out.writerow(HEAD.values())
        for item in ordered.values():
            out.writerow([round(x,7) if isinstance(x,float) else x for x in (item['row'][key] for key in HEAD)])
    tmp.replace(D/'collisions.csv')


def main():
    global D
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('cases',nargs='*')
    parser.add_argument('--directory',default='.',help='Trial subdirectory of batch18. Reuse subject meshes from batch18 if necessary.')
    parser.add_argument('--watch',type=float,default=0,help='Max seconds of inactivity while waiting for new inputs')
    parser.add_argument('--baseline',action='store_true')
    parser.add_argument('--resume',action='store_true')
    args = parser.parse_args(sys.argv[sys.argv.index('--')+1:] if '--' in sys.argv else None)
    D = (BASE/args.directory).resolve()
    if D!=BASE and D.parent!=BASE:raise ValueError(('Expected one trial directory under batch18',D))
    D.mkdir(exist_ok=True)
    def body_for(code):
        name=code[0]+'_body.npz'
        return D/name if (D/name).is_file() else BASE/name
    order = args.cases or CASES
    if any(n not in CASES for n in order):raise ValueError(order)
    records = {}
    prior = D/'collisions.json'
    if args.resume and prior.exists():records = json.loads(prior.read_text(encoding='utf8'))['cases']
    def stamp_for(code):
        paths=(D/(code+'.npz'), body_for(code), D/(code+'_q.npy'))
        try:return [x.stat().st_mtime_ns for x in paths]
        except FileNotFoundError:return None
    records = {k:v for k,v in records.items() if v.get('input_mtime_ns') and v['input_mtime_ns']==stamp_for(k)}
    r = Replay()
    if args.baseline:
        base = r.check('Twill120',REF/'Twill120.npz',ROOT/'standing_lab'/'patient.npz')
        atomic_json(D/'collisions_reference.json',base)
    save(records,r)
    start = time.monotonic()
    seen = {}
    while True:
        for code in order:
            src = D/(code+'.npz')
            body = body_for(code)
            stamp = stamp_for(code)
            if code in records and records[code].get('input_mtime_ns')==stamp:continue
            if code in records:
                del records[code]
                save(records,r)
            if stamp is None:continue
            if args.watch and seen.get(code)!=stamp:
                seen[code]=stamp
                continue
            try:details = r.check(code,src,body)
            except (zipfile.BadZipFile,EOFError) as err:
                if not args.watch:raise
                print(code,err,flush=True)
                continue
            if stamp_for(code)!=stamp:continue
            details['input_mtime_ns']=stamp
            records[code]=details
            save(records,r)
            start = time.monotonic()
        if all(n in records and records[n]['input_mtime_ns']==stamp_for(n) for n in order) or time.monotonic()-start>=args.watch:break
        time.sleep(2.)
    print('Completed',len(records),'cases. Missing',[n for n in order if n not in records],flush=True)


if __name__=='__main__':main()
