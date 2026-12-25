"""Record both jacket armholes at every solver frame. Requires numpy only.

python -B roundtrip/landmark_log.py roundtrip/NAME.npz
Optional --brief skips CSV writing, --fast omits mesh separation. The same
logic is available through analyze(npz_file, fast=False).
"""
import sys
import csv
import argparse
import json
from pathlib import Path
import numpy as np

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
SIDES = ('右','左')
LETTERS = 'RL'
NAMES = ('抓取点','肩点','袖底点','前弧中点','后弧中点')
ALTS = ('当帧前弧中点','当帧后弧中点','肩点与袖底直线中点')
NEAR_MM = 120.0
EPS = 1e-11


def norm(x):
    return np.linalg.norm(x, axis=-1)


def dot(x,y):
    return np.einsum('...i,...i->...',x,y)


def arc_weights(x):
    """Weights for a point halfway along each open polyline."""
    ds = norm(np.diff(x,axis=1))
    s = np.column_stack([np.zeros(len(ds)),np.cumsum(ds,axis=1)])
    h = s[:,-1]*.5
    k = np.minimum((s<=h[:,None]).sum(1)-1,ds.shape[1]-1)
    z = np.arange(len(x))
    w = np.clip((h-s[z,k])/np.maximum(ds[z,k],1.e-14),0,1)
    return k,w,s[:,-1]


def material_points(v,g,rest,tags):
    p = np.empty((len(v),2,5,3),float)
    alt = np.empty((len(v),2,3,3),float)
    rings = np.empty((len(v),2,32,3),float)
    weights = {}
    for k,side in enumerate(LETTERS):
        ids = tags[side+'_armscye']
        assert ids.shape==(32,) and ids[0]==tags[side+'_shoulder'][-1] and ids[16]==tags[side+'_side'][0]
        rings[:,k] = v[:,ids]
        p[:,k,0] = np.mean(v[:,g[k]],axis=1)
        p[:,k,1:3] = v[:,ids[[0,16]]]
        alt[:,k,2] = p[:,k,1:3].mean(1)
        weights[side] = {'grasp_ids':g[k].tolist(), 'shoulder_id':int(ids[0]), 'underarm_id':int(ids[16]),'ring_ids':ids.tolist()}
        for j,arc in enumerate((ids[:17],np.r_[ids[0],ids[:15:-1]])):
            a,w,d = arc_weights(rest[arc][None].astype(float))
            left,right = int(arc[a[0]]),int(arc[a[0]+1])
            p[:,k,3+j] = (1.-w[0])*v[:,left]+w[0]*v[:,right]
            weights[side]['front' if not j else 'rear'] = {'ids':[left,right], 'weight_of_second':float(w[0]), 'arc_mm':float(d[0]*1000)}
            # Local indices can change as the cloth stretches. Keep these separate.
            b,u,_ = arc_weights(v[:,arc].astype(float))
            z = np.arange(len(v))
            alt[:,k,j] = (1.-u[:,None])*v[z,arc[b]]+u[:,None]*v[z,arc[b+1]]
    return p,alt,rings,weights


def crossings(rings,joints):
    """Each ring is capped by a triangle fan. Cancel opposite crossings of folds."""
    starts = joints[:-1]
    d = np.diff(joints,axis=0)
    length = norm(d)
    prefix = np.r_[0,np.cumsum(length)]
    count,degree,chain_mm = [],[],[]
    # Batch integration limits RAM even when exporting thousands of frames.
    for p in np.array_split(rings,max(1,(len(rings)+23)//24)):
        c = np.mean(p,axis=-2)
        a = p-c[...,None,:]
        b = np.roll(a,-1,axis=-2)
        n = np.cross(a,b)
        det = np.einsum('...rc,sc->...sr',n,d)
        s = starts-c[...,None,:]
        t = -np.einsum('...sc,...rc->...sr',s,n)/np.where(abs(det)>1e-15,det,1.)
        q = s[...,None,:]+d[:,None,:]*t[...,None]
        n2 = np.maximum(dot(n,n),1e-30)[...,None,:]
        x = dot(np.cross(q,b[...,None,:,:]),n[...,None,:,:])/n2
        y = dot(np.cross(a[...,None,:,:],q),n[...,None,:,:])/n2
        # Half-open edges assign a hit on a fan spoke to only one triangle.
        hit = (x>0)&(y>=0)&(x+y<=1+EPS)&(t>=0)&(t<1)&(abs(det)>1e-15)
        count.append(np.sum(hit,axis=(-1,-2)))
        degree.append(np.sum(np.where(hit,np.sign(det),0),axis=(-1,-2)))
        dist = np.min(np.where(hit,prefix[:-1,None]+length[:,None]*t,np.inf),axis=(-1,-2))
        chain_mm.append(np.where(np.isfinite(dist),1000*dist,-1.))
    return np.concatenate(count),np.concatenate(degree),np.concatenate(chain_mm)


def above(tri,origins):
    """Vertical positive rays, first intersection height measured from the origin."""
    low = tri.min(1)
    high = tri.max(1)
    mask = ((high[:,:2]>=origins[:,:2].min(0)) & (low[:,:2]<=origins[:,:2].max(0))).all(1)
    mask &= (high[:,2]>=origins[:,2].min()) & (low[:,2]<=origins[:,2].max()+.3)
    if not mask.any():
        return np.full(len(origins),np.inf)
    x,y,z = tri[mask].transpose(1,0,2)
    u,v = y-x,z-x
    diff = origins[:,None,:]-x
    det = u[:,0]*v[:,1]-u[:,1]*v[:,0]
    denom = np.where(abs(det)>1e-17,det,1)
    a = (diff[...,0]*v[:,1]-diff[...,1]*v[:,0])/denom
    b = (u[:,0]*diff[...,1]-u[:,1]*diff[...,0])/denom
    dz = -diff[...,2]+u[:,2]*a+v[:,2]*b
    ok = (a>=0)&(b>=0)&(a+b<=1+EPS)&(abs(det)>1e-17)&(dz>0)&(dz<.3)
    return np.where(ok,dz,np.inf).min(1)


def coverage(v,tri,body):
    deltas = np.array([(x,y,0.) for x in (-.015,0.,.015) for y in (-.015,0.,.015)])
    origins = (body['j'][:,0,None,:]+deltas).reshape(-1,3)
    skin = above(body['v'][body['tri']],origins)
    result = np.zeros((len(v),2),int)
    for i,frame in enumerate(v):
        if np.max(frame[:,2]) < origins[:,2].min():
            continue
        garment = above(frame[tri],origins)
        result[i] = ((garment>skin)&np.isfinite(garment)).reshape(2,-1).sum(1)
    return result


def rim_dist(p,pt):
    d = np.roll(p,-1,axis=1)-p
    s = pt-p
    u = np.clip(dot(s,d)/np.maximum(dot(d,d),1e-20),0,1)
    return norm(s-u[:,:,None]*d).min(1)*1000


def sleeve_metrics(v,body,tags):
    result = {key:np.zeros((len(v),2),dtype=ty) for ty,keys in (
        (float,'arm_mm cuff_mm margin clear wrist_gap cuff_gap rear_gap'),
        (bool,'armhole cuff near off exposed threaded'),
        (int,'sleeve_count arm_hits cuff_hits'),
        ('<U12','stage')
    ) for key in keys.split()}
    for k,side in enumerate(LETTERS):
        idx = tags[side+'_sleeve'][:,:-1]
        joints = body['j'][k]
        wrist = joints[2]
        hand = body['v'][body[side]]
        sections = v[:,idx].astype(float)
        cnt,degree,distance = crossings(sections,joints)
        t = result
        for name,loc,arr in [('arm',0,'armhole'),('cuff',-1,'cuff')]:
            t[name+'_mm'][:,k] = distance[:,loc]
            t[name+'_hits'][:,k] = cnt[:,loc]
            t[arr][:,k] = abs(degree[:,loc])==1
        t['sleeve_count'][:,k] = np.sum(abs(degree)>0,1)
        opening = sections[:,0]
        cuff = sections[:,-1]
        t['margin'][:,k] = 1000*(cuff[:,:,2].min(1)-hand[:,2].max())
        t['clear'][:,k] = 1000*(hand[:,2].min()-sections[:,:,:,2].max((1,2)))
        t['wrist_gap'][:,k] = rim_dist(opening,wrist)
        t['cuff_gap'][:,k] = rim_dist(cuff,wrist)
        wrist_pos = norm(np.diff(joints[:3],axis=0)).sum()*1000
        t['near'][:,k] = (t['wrist_gap'][:,k]<=NEAR_MM)|((distance[:,0]>=0)&(abs(distance[:,0]-wrist_pos)<=NEAR_MM))
        t['rear_gap'][:,k] = 1000*(sections[:,:,:,1].min((1,2))-body['v'][:,1].max())
        t['off'][:,k] = ((t['clear'][:,k]>0)|(t['rear_gap'][:,k]>0))&(cnt.sum(1)==0)
        t['threaded'][:,k] = (abs(degree)==1).all(1)&(distance[:,0]<distance[:,-1])
        t['exposed'][:,k] = (t['margin'][:,k]>0)&t['threaded'][:,k]
        t['stage'][:,k] = np.select([t['off'][:,k], t['exposed'][:,k],t['cuff'][:,k],t['armhole'][:,k]],
                                    ['完全脱袖','全手露出','穿过袖口','袖筒内'],default='局部接近')
    return result


def hierarchy(tri):
    """Build a binary AABB tree over Morton-like axis median partitions."""
    n = len(tri)
    center = tri.mean(1)
    indices = (np.arange(1<<(n-1).bit_length()) % n).reshape(1,-1)
    while indices.shape[1]>1:
        group = indices.reshape(-1,indices.shape[-1])
        c = center[group]
        axis = np.ptp(c,axis=1).argmax(1)
        values = np.take_along_axis(c,axis[:,None,None],2)[...,0]
        order = np.argpartition(values,group.shape[1]//2,axis=1)
        indices = np.take_along_axis(group,order,1).reshape(2*len(group),-1)
    ids = indices.ravel()
    a = tri[ids].min(1)
    b = tri[ids].max(1)
    levels = [(a,b)]
    while len(a)>1:
        a,b = np.minimum(a[0::2],a[1::2]),np.maximum(b[0::2],b[1::2])
        levels.append((a,b))
    return levels[::-1],ids


def edge_face(p,t):
    """Return squared distance for point/face features, and segment/face crossings."""
    a,b,c=t[:,0],t[:,1],t[:,2]
    n=np.cross(b-a,c-a)[:,None,:]
    n2=np.maximum(dot(n,n),1e-32)
    d=dot(n,p-a[:,None,:])
    edge=np.roll(t,-1,axis=1)-t
    inward=np.cross(n,edge)
    # Test all vertices against all edges of the opposing triangle.
    planes=np.einsum('nvi,nwi->nvw',p-a[:,None,:],inward)-dot(t-a[:,None,:],inward)[:,None,:]
    valid=(planes>=0).all(-1)
    dist2=np.where(valid,d*d/n2,np.inf).min(1)
    dv=np.roll(d,-1,axis=1)-d
    u=-d/np.where(dv!=0,dv,1.)
    between=(u>=0)&(u<=1)&(dv!=0)
    q=planes+u[...,None]*(np.roll(planes,-1,axis=1)-planes)
    crossed=between&(q>=0).all(-1)
    return np.where(crossed.any(1),0.,dist2)


def pair_d2(a,b):
    """Triangle distance from both face-interior and segment features."""
    best=np.minimum(edge_face(a,b),edge_face(b,a))
    delta=a[:,:,None,:]-b[:,None,:,:]
    u=(np.roll(a,-1,axis=1)-a)[:,:,None,:]
    v=(np.roll(b,-1,axis=1)-b)[:,None,:,:]
    aa=np.maximum(dot(u,u),1e-27)
    ab=dot(u,v)
    bb=np.maximum(dot(v,v),1e-27)
    da=dot(delta,u)
    db=dot(delta,v)
    # Endpoints on the opposite edges include all endpoint and parallel cases.
    l=delta-np.clip(da/aa,-1,0)[...,None]*u
    r=delta-np.clip(db/bb,0,1)[...,None]*v
    best=np.minimum(best,np.minimum(dot(l,l),dot(r,r)).min((1,2)))
    det=aa*bb-ab*ab
    denom=np.where(det>0,det,1.)
    s=(ab*db-bb*da)/denom
    t=(aa*db-ab*da)/denom
    ok=(det>0)&(s>0)&(s<1)&(t>0)&(t<1)
    m=delta+s[...,None]*u-t[...,None]*v
    return np.minimum(best,np.where(ok,dot(m,m),np.inf).min((1,2)))


def closest(a,b):
    """Exact up to floating point and supplied triangle splits. Surface only."""
    a=np.asarray(a,float)
    b=np.asarray(b,float)
    ah,ai=hierarchy(a)
    bh,bi=hierarchy(b)
    x=y=np.zeros(1,int)
    inf=np.inf
    for depth in range(max(len(ah),len(bh))):
        if 0<depth<len(ah):
            x=np.r_[x*2,x*2+1]
            y=np.r_[y,y]
        if 0<depth<len(bh):
            x=np.r_[x,x]
            y=np.r_[y*2,y*2+1]
        da=min(depth,len(ah)-1)
        db=min(depth,len(bh)-1)
        al,au=ah[da]
        bl,bu=bh[db]
        gap=np.maximum(0.,np.maximum(al[x]-bu[y],bl[y]-au[x]))
        lower=dot(gap,gap)
        # A sampled vertex pair is an upper bound on the true minimum.
        cand=np.argpartition(lower,min(32,len(lower)-1))[:32]
        ax=ai[x[cand]<<(len(ah)-da-1)]
        by=bi[y[cand]<<(len(bh)-db-1)]
        upper=pair_d2(a[ax],b[by]).min()
        inf=min(inf,upper+1e-18)
        keep=lower<=inf
        x,y=x[keep],y[keep]
    pairs=np.unique(np.column_stack([ai[x],bi[y]]),axis=0)
    best=(np.inf,None,None)
    for block in np.array_split(pairs,max(1,(len(pairs)+1023)//1024)):
        d=pair_d2(a[block[:,0]],b[block[:,1]])
        ii=d.argmin()
        if d[ii]<best[0]:
            best=(float(np.sqrt(d[ii])),int(block[ii,0]),int(block[ii,1]))
    return best


def contiguous(mask):
    x=np.diff(np.r_[0,np.asarray(mask,int),0])
    return [[int(i)+1,int(j)] for i,j in zip(np.flatnonzero(x==1),np.flatnonzero(x==-1))]


def pair_frames(track,turn,source):
    pairs=np.full(len(track),-1,int)
    src=track[:turn+1].astype(float)
    for j in range(turn+1,len(track)):
        if source is not None:
            if not (0<=source[j]<=turn):
                continue
            i=int(source[j])
        elif 2*turn>=j and np.max(abs(track[j]-track[2*turn-j]))<1.e-7:
            i=2*turn-j
        else:
            d=np.sum((src-track[j])**2,axis=(1,2))
            i=int(np.argmin(d))
        pairs[j]=i
    return pairs


def analyze(filename,fast=False):
    with np.load(ROOT/'jacket_lab/JacketMesh.npz') as z:
        tags=dict(z)
    with np.load(ROOT/'standing_lab/patient.npz') as z:
        body=dict(z)
    with np.load(filename) as z:
        v=z['v']
        fps=float(z['fps'])
        planned=int(z['turn'])
        turn=min(len(v)-1,planned) if planned>=0 else len(v)-1
        track=np.asarray(z['track'][:len(v)],float)
        rest=z['rest'] if 'rest' in z else tags['v']
        g=z['g']
        source_name=next((key for key in ('source_idx','pair') if key in z and z[key].shape==(len(v),)),None)
        source=z[source_name] if source_name else None
        log=z['log'][:len(v),:2] if 'log' in z else np.full((len(v),2),-1)
        ttri=z['turn_tri'] if 'turn_tri' in z else None
    if len(v)!=len(track) or v.shape[1:]!=tags['v'].shape or g.shape[0]!=2 or not np.isfinite(v).all():
        raise ValueError('Input does not match the jacket material vertex layout.')
    points,alternates,rings,weights=material_points(v,g,rest,tags)
    result=sleeve_metrics(v,body,tags)
    f=tags['f']
    triangles=np.concatenate([f[:,[0,1,2]],f[:,[0,2,3]]])
    cover=coverage(v,triangles,body)
    pairs=pair_frames(track,turn,source)
    full_under=(min(body['v'][body[s],2].min() for s in LETTERS)-v[:,:,2].max(1))*1000
    full_behind=(v[:,:,1].min(1)-body['v'][:,1].max())*1000
    ground_mm=v[:,:,2].min(1)*1000
    # Keep the whole lower excursion, even where the fabric has moved too
    # far below the hand for the near-wrist flag to remain true.
    dense=np.zeros(len(v),bool)
    near_frames=np.flatnonzero(result['near'].any(1))
    if len(near_frames):
        pad=int(np.ceil(fps*.5))
        dense[max(0,near_frames[0]-pad):max(turn,near_frames[-1])+pad+1]=True
    result.update(points=points,alt=alternates,rings=rings,wrists=body['j'][:,2],turn=turn,time=np.arange(len(v))/fps,
                  fps=fps,cover=cover,track=track,pair=pairs,log=log,full_under=full_under,grip_error=1000*norm(points[:,:,0]-track),
                  full_behind=full_behind,dense=dense,ground_mm=ground_mm)
    valid=turn==planned
    summary={'frames':len(v),'fps':fps,'turn_frame':int(turn+1) if valid else None,'reached_turn':valid,
             'sample_every_frame':True,'reference':'rest' if not np.array_equal(rest,tags['v']) else 'nominal',
             'material':weights,'near_threshold_mm':NEAR_MM,'right_left_order':['R','L'],
             'body_cross_frames':contiguous(log[:,0]>0),'self_cross_frames':contiguous(log[:,1]>0),
             'collision_log_present':bool(np.all(log>=0)),
             'peak_grasp_error_mm':result['grip_error'].max(0).tolist(),
             'turn_clearance_mm':result['clear'][turn].tolist() if valid else None,
             'all_cloth_under_hands_mm':float(full_under[turn]) if valid else None,
             'all_cloth_behind_body_mm':float(full_behind[turn]) if valid else None,
             'minimum_cloth_height_mm':float(ground_mm.min()),
             'below_ground_frames':contiguous(ground_mm<0),
             'turn_both_sleeves_clear':bool(valid and result['off'][turn].all()),
             'both_clear_frames':contiguous(result['off'].all(1)),
             'both_exposed_frames':contiguous(result['exposed'].all(1)),
             'both_threaded_frames':contiguous(result['threaded'].all(1)),
             'both_covered_frames':contiguous((cover==9).all(1)),
             'near_wrist_frames':contiguous(result['near'].any(1)),
             'wrist_file_frames':contiguous(dense),
             'turn_coverage':cover[turn].tolist() if valid else None,
             'start_coverage':cover[0].tolist(),'end_coverage':cover[-1].tolist(),
             'start_margin_mm':result['margin'][0].tolist(),
             'end_margin_mm':result['margin'][-1].tolist(),
             'start_threaded':result['threaded'][0].tolist(),'end_threaded':result['threaded'][-1].tolist(),
             'start_cuff_chain_mm':result['cuff_mm'][0].tolist(),'end_cuff_chain_mm':result['cuff_mm'][-1].tolist(),
             'start_armhole_chain_mm':result['arm_mm'][0].tolist(),'end_armhole_chain_mm':result['arm_mm'][-1].tolist(),
             'end_exposed':result['exposed'][-1].tolist(),
             'paired_by':source_name or 'mirror_or_closest_TCP_command',
             'duration_s':float((len(v)-1)/fps)}
    for k,s in enumerate(LETTERS):
        summary[s]={key:contiguous(result[key][:,k]) for key in ('armhole','cuff','threaded','exposed','near','off')}
    if valid and not fast:
        use_native=ttri is not None and ttri.ndim==2 and ttri.shape[1]==3
        tri=ttri if use_native else triangles
        d,a,b=closest(v[turn][tri],body['v'][body['tri']])
        summary.update(turn_surface_gap_mm=d*1000,
                       gap_triangle_ids=[a,b],
                       turn_triangles='turn_tri' if use_native else 'fixed_02',
                       closest_cloth_vertices=tri[a].tolist(),
                       closest_body_vertices=body['tri'][b].tolist())
    if np.any(pairs>=0):
        u=pairs>=0
        delta=1000*norm(points[u]-points[pairs[u]])
        cmd=1000*norm(track[u]-track[pairs[u]])
        summary.update(reverse_pair_count=int(u.sum()),max_command_diff_mm=float(cmd.max()),
                       return_point_errors_mm=delta[-1].tolist(),
                       peak_point_errors_mm=delta.max(0).tolist())
    return result,summary


def headings(labels,axes='XYZ'):
    return [s+key+'_'+axis+'_mm' for s in SIDES for key in labels for axis in axes]


def tracking_note(prefix,m,s):
    def mm(v):
        return ' / '.join(f'{x:.2f}' for x in v)+' mm'
    def ranges(key):
        return '、'.join((f'{a}–{b}' if a!=b else str(a)) for a,b in s[key]) or '无'
    def link(file,text):
        return f'[{text}](<{prefix.name}_{file}>)'
    n=s['frames']
    dt=1000/s['fps']
    text=[
        '# 外套十点轨迹与袖筒检查',
        '',
        f'共 {n} 帧，时长 {s["duration_s"]:.3f} 秒。每 {dt:.3f} 毫秒记录一次，保留输入序列的全部帧。'
        '下表帧号从 1 开始，时间从 0 开始，区间含首尾。数值左右顺序一律先人物右侧，再人物左侧。',
        '',
        '位置采用场景世界坐标，单位为毫米。X 正方向为人物左侧，Y 负方向为人物正前方，Z 正方向向上。'
        '三维点由夹克控制网格直接读取，并未使用相机估计。',
        '',
        '## 记录表',
        '',
        '| 文件 | 内容 |',
        '|---|---|',
        f'| {link("points.csv","全程十点")} | 每侧抓取区域中心、肩点、袖底点、前弧和后弧的材料中点，另附两个腕关节。 |',
        f'| {link("wrist.csv","近腕段")} | 同一组点，摘取第 {ranges("wrist_file_frames")} 帧。 |' if s['wrist_file_frames'] else
        f'| {link("wrist.csv","近腕段")} | 未达到近腕门限。 |',
        f'| {link("rings.csv","完整袖窿")} | 每侧 32 个材料顶点，00 为肩点，沿前片到 16 袖底，再沿后片回到肩点。 |',
        f'| {link("arcs.csv","其他中点")} | 每一帧按变形后的弧长重新平分前后两弧，另列肩点和袖底之间的直线中点。 |',
        f'| {link("status.csv","穿脱检查")} | 记录袖口、袖窿、手腕及双肩覆盖条件，含全衣最低高度和交叉面片数。 |',
        f'| {link("return.csv","反向误差")} | 每个配对帧的抓点指令差值及 10 个材料点的三维欧氏距离。 |',
        f'| {link("summary.json","顶点编号与汇总")} | 顶点编号从 0 开始，前后弧各给出两端顶点和第二个顶点的插值权重。 |',
        '',
        '肩点固定在肩缝与袖山的交点，袖底点固定在侧缝上端。它们不会随着衣片翻转改选为当前最高或最低点。'
        '前后弧中点在参考版型上按累计弧长各取一半，之后沿用同一对顶点和同一插值比例，因此可比较同一块布料的出发和返回位置。',
        '',
        f'当袖窿边到腕关节的最近距离，或骨线上袖窿交点到腕关节的距离，不超过 {NEAR_MM:.0f} mm 时，标记该侧近腕。'
        f'任一侧达到门限的帧为 {ranges("near_wrist_frames")}。近腕表从首次达到门限前约半秒开始，'
        '保留整个下行余段及转折，若有回程则保留到最后一次近腕后约半秒。摘录沿用原始采样间隔，没有补造中间帧。',
        '',
        '## 几何结果',
        '',
        f'- 双侧完全退出袖筒的帧为 {ranges("both_clear_frames")}。同侧整条袖子低于手部最低点或退至全身最后方，并且 24 个横截面均无骨线交点时，标记完全脱袖。',
        f'- 双臂贯穿整条袖筒的帧为 {ranges("both_threaded_frames")}。每个袖筒从袖窿到袖口共检查 24 圈。'
        '各圈以中心及相邻顶点构成三角扇，检查从肩、肘、腕延伸至中指末端的骨线。每圈有向穿越数的绝对值均为 1，且沿骨线先经过袖窿、再经过袖口，才计为贯穿。',
        f'- 两侧肩部均覆盖全部采样点的帧为 {ranges("both_covered_frames")}。每个肩关节周围用 3 × 3 个点，间隔 15 mm，朝上检测 300 mm，衣料须位于皮肤外侧。'
        f'起始为 {s["start_coverage"][0]}/9、{s["start_coverage"][1]}/9，末帧为 {s["end_coverage"][0]}/9、{s["end_coverage"][1]}/9。',
        f'- 两侧袖口最低点相对手部网格最高点的高度差，起始为 {mm(s["start_margin_mm"])}，末帧为 {mm(s["end_margin_mm"])}。'
        '正值表示全手已露出。原本覆盖一部分手腕的长袖，正确穿着时也可能是负值。沿骨线距离为 −1 时表示没有交点。',
        f'- 抓持区域中心相对指令的最大位置差为 {mm(s["peak_grasp_error_mm"])}。全程衣物最低高度为 {s["minimum_cloth_height_mm"]:.2f} mm。',
    ]
    if s['reached_turn']:
        text.append(f'- 转折点在第 {s["turn_frame"]} 帧。手部最低点减同侧袖子最高点为 {mm(s["turn_clearance_mm"])}。'
                    f'整件外套位于人物最后方的余量为 {s["all_cloth_behind_body_mm"]:+.2f} mm，只有正值才说明可沿前后方向用一个平面分隔整件衣服与人体。')
    else:
        text.append('- 记录在计划转折点前结束。')
    if 'turn_surface_gap_mm' in s:
        mode='输入序列给定的三角面' if s['turn_triangles']=='turn_tri' else '按四边形的 0–2 对角线剖分的三角面'
        text.append(f'- 转折帧整衣到身体表面的最小三角面间距为 {s["turn_surface_gap_mm"]:.3f} mm。计算使用{mode}。正间距不单独证明衣物没有绕住肢体。')
    if 'reverse_pair_count' in s:
        match='输入序列指定的对应帧' if s['paired_by'] in ('pair','source_idx') else '时间镜像，若指令不匹配则选取两抓点指令合计平方距离最小的下脱帧'
        text.append(f'- {s["reverse_pair_count"]} 个回程帧采用{match}。配对抓点指令最大差为 {s["max_command_diff_mm"]:.4f} mm。')
    if not s['collision_log_present']:
        text.append('- 输入未附完整逐帧交叉面片计数。状态表中的 −1 表示未检验，请另查碰撞审计。')
    else:
        text.append(f'- 输入报告中，衣物与人体相交的帧为 {ranges("body_cross_frames")}，衣物自交的帧为 {ranges("self_cross_frames")}。')
    text+=['','以上为逐帧几何检查，不能排除帧间穿透、局部褶皱和手指挂住衣料。完整穿着还需同时检查袖筒、手部、肩部及碰撞。','']
    return '\n'.join(text)


def write_outputs(filename,m,s,brief=False):
    prefix=Path(filename).with_suffix('')
    def target(suffix):return prefix.parent/(prefix.name+'_'+suffix)
    target('summary.json').write_text(json.dumps(s,ensure_ascii=False,indent=2),encoding='utf8')
    np.savez_compressed(target('metrics.npz'),**m)
    if brief:return
    keys=['帧','时间_s','行程','右袖窿近腕','左袖窿近腕']
    def row(i):
        phase='向下脱衣' if i<m['turn'] or not s['reached_turn'] else ('最低位置' if i==m['turn'] else '向上回穿')
        return [i+1,round(m['time'][i],7),phase,*m['near'][i].astype(int)]
    def table(suffix,fields,rows):
        with target(suffix).open('w',newline='',encoding='utf-8-sig') as f:
            w=csv.writer(f)
            w.writerow(fields)
            w.writerows(rows)
    def xyz(x):return (np.asarray(x,dtype=float).ravel()*1000).round(4).tolist()
    wr=xyz(m['wrists'])
    count=range(s['frames'])
    def mark(i):return row(i)+xyz(m['points'][i])+wr
    primary=keys+headings(NAMES)+headings(['腕关节'])
    table('points.csv',primary,(mark(i) for i in count))
    table('wrist.csv',primary,(mark(i) for i in count if m['dense'][i]))
    table('arcs.csv',keys+headings(ALTS),(row(i)+xyz(m['alt'][i]) for i in count))
    table('rings.csv',keys+headings([f'袖窿环{j:02d}' for j in range(32)]),(row(i)+xyz(m['rings'][i]) for i in count))
    details=[
        ('stage','穿袖状态'),('armhole','骨线贯穿袖窿'),('cuff','骨线贯穿袖口'),
        ('arm_hits','骨线袖窿原始交点数'),('cuff_hits','骨线袖口原始交点数'),
        ('sleeve_count','骨线贯穿袖筒截面数_24'),('threaded','整袖贯穿'),('arm_mm','肩到袖窿沿骨线_mm'),('cuff_mm','肩到袖口沿骨线_mm'),
        ('margin','袖口最低点高于手部_mm'),('clear','整条衣袖低于手部_mm'),
        ('wrist_gap','腕关节到袖窿边最近距离_mm'),('cuff_gap','腕关节到袖口边最近距离_mm'),
        ('cover','肩覆盖数_9'),('grip_error','抓点与指令误差_mm')]
    def value(x):
        if isinstance(x,(bool,np.bool_,int,np.integer)):return int(x)
        if isinstance(x,str):return x
        return round(float(x),4)
    def diagnostic(i):
        return (row(i)+[value(m[key][i,k]) for k in range(2) for key,_ in details]+[value(m['full_under'][i]),value(m['full_behind'][i]),value(m['ground_mm'][i]),*m['log'][i].astype(int)])
    table('status.csv',keys+[side+n for side in SIDES for _,n in details]+['全衣低于双手_mm','全衣后退超过人体_mm','衣物最低高度_mm','衣物人体相交三角形对','衣物自交三角形对'],
          (diagnostic(i) for i in count))
    def residual(i):
        j=m['pair'][i]
        return [i+1,j+1,*np.round(norm(m['track'][i]-m['track'][j])*1000,4),*np.round(norm(m['points'][i]-m['points'][j]).ravel()*1000,4)]
    table('return.csv',['回穿帧','对应下脱帧','右抓点指令差_mm','左抓点指令差_mm']+
          [s+n+'偏差_mm' for s in SIDES for n in NAMES],(residual(i) for i in count if m['pair'][i]>=0))
    target('tracking.md').write_text(tracking_note(prefix,m,s),encoding='utf8')


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('files',type=Path,nargs='+')
    parser.add_argument('--brief',action='store_true',help='write only metrics.npz and summary.json')
    parser.add_argument('--fast',action='store_true',help='skip minimum surface distance calculation')
    args=parser.parse_args()
    for name in args.files:
        data,summary=analyze(name,fast=args.fast)
        write_outputs(name,data,summary,brief=args.brief)
        keys=['frames','turn_frame','both_clear_frames','near_wrist_frames','both_exposed_frames','turn_surface_gap_mm',
              'turn_clearance_mm','start_coverage','end_coverage','end_margin_mm','body_cross_frames','self_cross_frames']
        print(name.name, {k:summary[k] for k in keys if k in summary},flush=True)


if __name__=='__main__':
    main()
