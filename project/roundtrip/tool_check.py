"""Blender: -b --factory-startup pass1_physics.blend --python tool_check.py -- --step 10"""
import argparse, csv, json, sys, time
from collections import Counter, defaultdict
from pathlib import Path
import bpy
from mathutils.bvhtree import BVHTree
import numpy as np

DIR = Path(__file__).resolve().parent
sys.path.insert(0, str(DIR))
from route import pattern


def mesh_data(mesh):
    v = np.empty((len(mesh.vertices),3), np.float32)
    t = np.empty((len(mesh.loop_triangles),3), np.int32)
    mesh.vertices.foreach_get('co', v.ravel())
    mesh.loop_triangles.foreach_get('vertices', t.ravel())
    return v.astype(float),t


def tree(v,t):
    return BVHTree.FromPolygons(v.tolist(),t.tolist(),all_triangles=True)


def intersection_points(a,b):
    """Segment endpoints for triangle pairs already accepted by Blender's BVH.

    Cross each edge with the other face and keep points inside the triangle.
    """
    def edge_hits(P,Q):
        start = P
        d = np.roll(P,-1,axis=1) - P
        u,v = (Q[:,j:j+1]-Q[:,:1] for j in (1,2))
        n = np.cross(u,v)
        den = (n*d).sum(2)
        s = Q[:,:1] - start
        val = (n*s).sum(2) / np.where(abs(den)>1.e-20,den,1.)
        mask = (np.abs(den)>1.e-20) & (val>=-1.e-5) & (val<=1.00001)
        p = start + d * val[:,:,None]
        t = p-Q[:,:1]
        div = np.maximum((n*n).sum(2),1.e-32)
        x = (np.cross(t,v)*n).sum(2) / div
        y = (np.cross(u,t)*n).sum(2) / div
        mask &= (x>=-1.e-5) & (y>=-1.e-5) & (x+y<=1.00001)
        return p,mask
    p,m = edge_hits(a,b)
    q,n = edge_hits(b,a)
    M = np.hstack((m,n))
    ids,j = np.where(M)
    pts = np.concatenate((p,q),axis=1)[ids,j]
    other = np.flatnonzero(~M.any(1))
    if len(other):
        # Rare numerical or coplanar case. Bound the approximation to the smaller face.
        a0,b0 = a[other],b[other]
        sz = lambda tri: np.linalg.norm(np.ptp(tri,axis=1),axis=1)
        mids = np.where((sz(a0)<sz(b0))[:,None],a0.mean(1),b0.mean(1))
        ids,pts = np.r_[ids,other],np.vstack((pts,mids))
    return ids,pts,len(other)


def run(step):
    started = time.perf_counter()
    s = bpy.context.scene
    scale = s.unit_settings.scale_length
    case = Path(bpy.data.filepath).stem.removesuffix('_physics')
    garment = next(o for o in s.objects if o.name.startswith('Jacket'))
    tips = [s.objects[c+'  |  门襟抓点'] for c in 'AB']
    v,t = mesh_data(garment.data)
    with np.load(DIR/(case+'.npz')) as a:
        frames = a['v']
        grasp = a['g']
        rest = a['rest']
        turn = int(a['turn'])
        if not np.array_equal(a['turn_tri'],t):
            raise ValueError('Scene triangles do not match simulated mesh')
    assert s.frame_end == len(frames)
    _,_,_,names,_ = pattern()
    region = np.repeat(names,2)
    rest_xyz = rest[t].mean(1)
    patch = rest[grasp].mean(1)
    material_distance = np.linalg.norm(rest_xyz[:,None,:]-patch[None,:,:],axis=2)*1000
    spheres = ('AP th_distal_link','AP if_distal_link','Jaw 1','Jaw 2')
    parts = {}
    graph = bpy.context.evaluated_depsgraph_get()
    for o in s.objects:
        if o.type!='MESH' or not o.name.startswith(('A  |  ','B  |  ','安装背板','X  |  ','墙面','踢脚线','地坪','槽口','限位')):continue
        rigid = o.evaluated_get(graph)
        w,f = mesh_data(rigid.data)
        parts[o] = (w,f,tree(w,f),np.array(rigid.bound_box))
    print('parts',len(parts),'scale',scale,'step',step,flush=True)
    assert len(parts)>=48
    sample = sorted(set(range(1,len(frames)+1,step))|{turn+1,len(frames)})
    labels = ['grasp','tool','body','over30','over50','any']
    report = {'source': Path(bpy.data.filepath).name,'frame_stride':step,'samples':len(sample),
              'fps':s.render.fps,'turn_frame':turn+1,'parts':len(parts),
              'scope':'Discrete triangle surface intersections, evaluated cloth mesh and rigid robot mesh transforms. No depth, force or continuous-time test.',
              'grasp_rule':'Thumb/index distal link or gripper jaw, point within 30 mm of same TCP, own front panel with rest triangle centroid within 50 mm of the grasp patch. This is a contact-zone heuristic only.',
              'tool_rule':'Remaining hand/gripper intersections, including remote panels and tip contacts beyond the zone.',
              'body_rule':'NERO and adapters only. Rails, plates and mounting hardware are in fixture. Floor and wall are in room.',
              'over30_over50_rule':'Tool-only intersections outside TCP distance, regardless of material.',
              'distance_mm':'Farthest surface crossing location from its assigned TCP, not penetration depth. Coplanar fallback uses smaller face centroid.'}
    category = defaultdict(set)
    panel = defaultdict(set)
    furthest = {}
    summary = []
    maxerr = 0.
    fallback = 0
    total_pairs = 0
    for ii,frame in enumerate(sample):
        s.frame_set(frame)
        dg = bpy.context.evaluated_depsgraph_get()
        cloth = garment.evaluated_get(dg)
        pos = np.empty_like(v,dtype='f')
        cloth.data.vertices.foreach_get('co',pos.ravel())
        T = np.array(cloth.matrix_world)[:3]*scale
        pos = pos@T[:,:3].T + T[:,3]
        delta = np.max(abs(pos-frames[frame-1]))
        maxerr = max(maxerr,delta)
        if delta>3.e-6:raise ValueError((frame,delta))
        tcp = np.array([o.matrix_world.translation[:] for o in tips])*scale
        corners = pos[t]
        mn,mx = corners.min(1),corners.max(1)
        lo,hi = mn.min(0),mx.max(0)
        per_side = [Counter(),Counter()]
        peak = [(0,'',''),(0,'','')]
        static = Counter()
        unique = [set(),set()]
        for obj,(w,f,bvh,box) in parts.items():
            transform = np.array(obj.matrix_world)[:3]*scale
            R,p = transform[:,:3],transform[:,3]
            bounds = box@R.T+p
            a,b = bounds.min(0)-1.e-6,bounds.max(0)+1.e-6
            if (lo>b).any() or (hi<a).any():continue
            keep = np.ones(len(t),bool)
            for axis in range(3):
                keep &= (mn[:,axis]<=b[axis]) & (mx[:,axis]>=a[axis])
            selection = np.flatnonzero(keep)
            if not len(selection):continue
            P = (corners[selection].reshape(-1,3)-p)@np.linalg.inv(R).T
            hits = tree(P,np.arange(len(P)).reshape(-1,3)).overlap(bvh)
            if not hits:continue
            left,right = np.array(hits).T
            cloth_ids = selection[left]
            ids,pts,count = intersection_points(corners[cloth_ids],w[f[right]]@R.T+p)
            fallback += count
            total_pairs += len(hits)
            k = int(obj.name.startswith('B'))
            name = obj.name.split('|')[-1].strip()
            normal_tool = name.startswith(('AP ','Jaw ','夹爪'))
            movable = normal_tool or name.startswith(('NERO ','转接环'))
            if not movable:
                typ = 'room' if name.startswith(('墙面','踢脚线','地坪')) else 'fixture'
                static[typ] += len(hits)
                category[typ].add(frame)
                for cloth_region in np.unique(region[cloth_ids]):
                    key = ' / '.join(['static',typ,obj.name,cloth_region])
                    panel[key].add(frame)
                    z = ids[np.nonzero(region[cloth_ids[ids]]==cloth_region)[0]]
                    if key not in furthest or furthest[key]['pairs']<len(np.unique(z)):
                        on_panel = region[cloth_ids[ids]]==cloth_region
                        furthest[key] = {'pairs':int(len(np.unique(z))),'frame':frame,
                                         'xyz_mm':(pts[on_panel].mean(0)*1000).tolist()}
                continue
            side = 'AB'[k]
            lengths = np.linalg.norm(pts-tcp[k],axis=1)*1000
            dist = np.zeros(len(hits))
            np.maximum.at(dist,ids,lengths)
            ix = np.zeros(len(hits),int)
            match = np.where(lengths==dist[ids])[0]
            ix[ids[match]] = match
            expected = (name in spheres) & (dist<=30) & (region[cloth_ids]==('RL'[k]+'_front')) & (material_distance[cloth_ids,k]<=50)
            types = np.where(expected,'grasp','tool' if normal_tool else 'body')
            for label,which in [('grasp',types=='grasp'),('tool',types=='tool'),('body',types=='body'),('over30',normal_tool & (dist>30)),('over50',normal_tool & (dist>50)),('any',dist>=0)]:
                if not which.any():continue
                category[side+'_'+label].add(frame)
                category['both_'+label].add(frame)
                per_side[k][label] += int(which.sum())
            unique[k].update(cloth_ids.tolist())
            for typ in np.unique(types):
                for cloth_region in np.unique(region[cloth_ids[types==typ]]):
                    group = (types==typ) & (region[cloth_ids]==cloth_region)
                    key = ' / '.join([side,typ,name,cloth_region])
                    panel[key].add(frame)
                    j = int(np.where(group,dist,-1).argmax())
                    if key not in furthest or furthest[key]['distance_mm']<dist[j]:
                        furthest[key] = {'distance_mm':float(dist[j]),'frame':frame,
                            'xyz_mm':(pts[ix[j]]*1000).tolist(),'tcp_mm':(tcp[k]*1000).tolist(),
                            'triangle':int(cloth_ids[j]),'rest_triangle_to_patch_mm':float(material_distance[cloth_ids[j],k])}
            j = int(dist.argmax())
            if dist[j]>peak[k][0]:peak[k] = (dist[j],name,region[cloth_ids[j]])
        row = [frame,round((frame-1)/s.render.fps,8)]
        for k in range(2):
            row += [per_side[k][label] for label in labels]+[len(unique[k]),*peak[k]]
        summary.append(row+[static['fixture'],static['room']])
        if ii%50==0 or ii+1==len(sample):
            print(frame,'/',s.frame_end,'elapsed',round(time.perf_counter()-started,2),'max_mm',peak,flush=True)
    def spans(frames):
        out = []
        for x in sorted(frames):
            if out and x<=out[-1][1]+step:out[-1][1] = x
            else:out.append([x,x])
        return out
    report['counts'] = {key:len(category[key]) for key in [side+'_'+label for side in ['A','B','both'] for label in labels]}
    for label in ('fixture','room'):
        report['counts'][label] = len(category[label])
    report['static_peak'] = 'Static or support groups show the frame with most intersecting pairs and their mean location, not distance.'
    report['category_frames'] = {key:sorted(values) for key,values in category.items()}
    report['both_means'] = 'Union of frames on either side. Categories may overlap within a frame.'
    report['part_panel'] = {key:dict(frames=len(panel[key]),intervals=spans(panel[key]),peak=furthest[key]) for key in sorted(panel)}
    report['total_triangle_pairs'] = total_pairs
    report['fallback_pairs'] = fallback
    report['max_cloth_coordinate_error_mm'] = maxerr*1000
    output = DIR/(case+'_tools'+('_sample' if step>1 else ''))
    with output.with_suffix('.csv').open('w',encoding='utf-8-sig',newline='') as file:
        writer = csv.writer(file)
        columns = ['抓持区面片对','其他夹具面片对','本体面片对','超30mm面片对','超50mm面片对','所有相交面片对','涉及衣片三角面数','最远交点距TCP_mm','最远交点部件','最远交点衣片']
        writer.writerow(['帧','时间_s']+[prefix+key for prefix in ('A右_','B左_') for key in columns]+['安装和滑轨相交面片对','墙地相交面片对'])
        writer.writerows(summary)
    output.with_suffix('.json').write_text(json.dumps(report,ensure_ascii=False,indent=2),encoding='utf-8')
    print('counts',report['counts'],'fallback',fallback,'pairs',total_pairs,flush=True)


if __name__ == '__main__':
    parser = argparse.ArgumentParser()
    parser.add_argument('--step',type=int,default=1)
    args = parser.parse_args(sys.argv[sys.argv.index('--')+1:] if '--' in sys.argv else [])
    if args.step<1:parser.error('step must be positive')
    run(args.step)
