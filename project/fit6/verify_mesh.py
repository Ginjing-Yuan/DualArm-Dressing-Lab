"""Independent Blender BVH checks of tailored jackets in fit6 (m, world space).
Blender -b --factory-startup -P fit6/verify_mesh.py -- sweep   (new cut/ready)
Blender -b --factory-startup -P fit6/verify_mesh.py -- static  (legacy rest/hanging)
Blender -b --factory-startup -P fit6/verify_mesh.py -- motion RUN --who A1 --micro
The unstressed pattern is tested for self-intersections only, without a body.
The suspended garment is transformed into each posture's simulation origin.
Pairs of garment triangles sharing a vertex are excluded, ordered duplicates
are counted once. Human contact counts are intersecting triangle pairs.
No finite set of samples proves collision-free continuous motion.
"""
import argparse,csv,sys,json,time
from pathlib import Path
from functools import lru_cache
import numpy as np
from mathutils.bvhtree import BVHTree
D=Path(__file__).resolve().parent
B=D.parent/'batch18'
def tree(v,t):
    assert np.isfinite(v).all()
    return BVHTree.FromPolygons(v.tolist(),t,all_triangles=True)
def topology(t):
    assert t.min()>=0 and t.max()<4518 and t.shape==(8776,3)
    tt=t.tolist()
    return tt,list(map(set,tt))
def geom(v,top):
    assert v.shape==(4518,3)
    tt,indices=top
    surf=tree(v,tt)
    hits=[(i,j) for i,j in surf.overlap(surf) if i<j and indices[i].isdisjoint(indices[j])]
    return surf,hits
@lru_cache(None)
def human(who):
    with np.load((B if len(who)==1 else D)/(who+'_body.npz')) as data:
        return tree(data['v'],data['tri'].tolist())
def dz_mm(code):
    # Precisely the wrist skin vertices used by cases.subject().
    idx=[18875,20516]
    z0=np.load(B/'F_body.npz')['v'][idx,2]
    z1=np.load(B/(code[0]+'_body.npz'))['v'][idx,2]
    return int(np.rint(1000*(z1-z0).mean()))
def report(path,headers,rows):
    with path.open('w',encoding='utf-8-sig',newline='') as out:
        w=csv.writer(out);w.writerow(headers);w.writerows(rows)
def area_min(v,t):
    p,q,r=v[t].transpose(1,0,2)
    return float(np.linalg.norm(np.cross(q-p,r-p),axis=1).min()*5e5)
def initial():
    ref=next(iter(sorted(D.glob('??_hanging.npz'))))
    tri=np.load(ref)['tri']
    top=topology(tri)
    rows=[];details={}
    for code in (b+s for b in 'ABCDEF' for s in 'SML'):
        p=np.load(D/(code+'_rest.npy'))
        g0,self0=geom(p,top)
        f=D/(code+'_hanging.npz')
        row=[code,len(self0),round(area_min(p,tri),4)]
        details[code]=dict(rest=self0)
        if f.exists():
            with np.load(f) as z:
                assert np.array_equal(z['tri'],tri) and np.isfinite(z['vel']).all()
                v=z['p'].copy()
            dz=dz_mm(code)
            _,raw=geom(v,top)
            v[:,1]+=.120
            v[:,2]+=dz*.001
            g,hits=geom(v,top)
            body=[g.overlap(human(code[0]+s)) for s in '12']
            row.extend([len(raw),120,dz,len(hits),*(len(ls) for ls in body),round(area_min(v,tri),4)])
            details[code].update(hanging=raw,placed=hits,body1=body[0],body2=body[1])
        else:row.extend(['']*7)
        print(*row,flush=True);rows.append(row)
    report(D/'mesh_initial.csv',['组合','纸样自交对','纸样最小三角形面积_mm2','原始悬垂自交对','前后平移_mm','上下平移_mm','就位自交对','握拳衣人相交对','半握拳衣人相交对','悬垂最小三角形面积_mm2'],rows)
    (D/'mesh_initial_pairs.json').write_text(json.dumps(details,indent=2),encoding='utf8')
def sweep(version='current'):
    """Scan the requested axis. Also bisect the last transition to 1 mm.
    'minimum' only applies to the specified tests; it is not a safety margin.
    """
    pattern,settled,prefix=(('cut','ready','mesh_ready') if version=='current' else ('rest','hanging','mesh_legacy'))
    ds=list(range(0,121,20))
    rows=[];tested=[];pairs={}
    ref=next(iter(sorted(D.glob('??_ready.npz'))+sorted(D.glob('??_hanging.npz'))))
    tri=np.load(ref)['tri']
    top=topology(tri)
    for code in (b+s for b in 'ABCDEF' for s in 'SML'):
        rest=np.load(D/(code+'_'+pattern+'.npy'))
        rest_hits=geom(rest,top)[1]
        dz=dz_mm(code)
        row=[code,len(rest_hits),round(area_min(rest,tri),4),dz]
        pairs[code]=dict(rest=rest_hits)
        f=D/(code+'_'+settled+'.npz')
        if f.exists():
            with np.load(f) as z:
                assert np.array_equal(z['tri'],tri) and np.isfinite(z['vel']).all()
                v=z['p'].copy()
            g,raw=geom(v,top)
            row.extend([len(raw),round(area_min(v,tri),4)])
            pairs[code].update(hanging=raw)
            bodies=[human(code[0]+s) for s in '12']
            cache={}
            def check(offset):
                if offset not in cache:
                    p=v.copy();p[:,1]+=offset*.001;p[:,2]+=dz*.001
                    surf=tree(p,top[0])
                    body=[surf.overlap(b) for b in bodies]
                    cache[offset]=[len(a) for a in body]
                    if any(cache[offset]):pairs[code][str(offset)]=body
                return cache[offset]
            for mm in ds:row.extend(check(mm))
            def threshold(k):
                def hit(mm):
                    h=check(mm)
                    return h[k]>0 if k<2 else max(h)>0
                blocked=[mm for mm in ds if hit(mm)]
                if not blocked:return 0
                lo=max(blocked)
                if lo==ds[-1]:return -1
                hi=lo+20
                while hi-lo>1:
                    mid=(lo+hi)//2
                    if hit(mid):lo=mid
                    else:hi=mid
                return hi
            values=[threshold(k) for k in range(3)]
            m0=next((mm for mm in ds if mm>=values[-1]),-1) if values[-1]>=0 else -1
            # Recheck the actual placed geometry, including the coarse common
            # choice. A rigid translation leaves triangle adjacency unchanged.
            p60=v.copy();p60[:,1]+=.060;p60[:,2]+=dz*.001
            _,s60=geom(p60,top)
            pairs[code]['self_60']=s60
            p101=v.copy();p101[:,1]+=.101;p101[:,2]+=dz*.001
            _,s101=geom(p101,top)
            pairs[code]['self_101']=s101
            row.extend(values+[m0,len(s60),*check(65),len(s101),*check(101)])
            tested.append((code,values[-1],m0))
        else:row.extend(['']*(2+2*len(ds)+10))
        rows.append(row)
        print(*row,flush=True)
    headings=['组合','纸样自交对','纸样最小三角形面积_mm2','上下平移_mm','悬垂自交对','悬垂最小三角形面积_mm2']
    headings+=[s+'_Y偏移'+str(m)+'mm_衣人相交对' for m in ds for s in ['握拳','半握拳']]
    headings+=['握拳末次清除估计_mm','半握拳末次清除估计_mm','共同末次清除估计_mm','共同最小测试档_mm','平移60mm自交对','握拳_Y偏移65mm_衣人相交对','半握拳_Y偏移65mm_衣人相交对','平移101mm自交对','握拳_Y偏移101mm_衣人相交对','半握拳_Y偏移101mm_衣人相交对']
    report(D/(prefix+'.csv'),headings,rows)
    (D/(prefix+'_pairs.json')).write_text(json.dumps(pairs),encoding='utf8')
    if tested:print('Completed',len(tested),'highest clearance offset mm',max(tested,key=lambda t:t[1]),'unsolved',[t[0] for t in tested if t[1]<0],flush=True)
def prefix(run,who,pattern,z,samples,sub):
    """Re-use only byte-identical solver states, never a frame interpolation."""
    if len(run)<4 or sub<=1:return None,[],{}
    # Prefer the long original track, then an already audited end adjustment.
    for prior in [run[:3],run[:3]+'b',run[:3]+'c',run[:3]+'d',run[:3]+'e']:
        root=D/(prior+'_mesh_micro')
        meta=root.with_suffix('.json')
        if prior==run or not meta.exists():continue
        inputs=[D/(prior+'_steps.npy'),D/(prior+'.npz'),(B if len(who)==1 else D)/(who+'_body.npz')]
        notes=[meta,root.with_suffix('.csv'),root.with_name(root.name+'_pairs.json')]
        if not all(f.exists() for f in inputs+notes):continue
        if max(f.stat().st_mtime for f in inputs)>min(f.stat().st_mtime for f in notes):continue
        old=json.loads(meta.read_text('utf8'))
        if old['who']!=who or old['pattern']!=pattern or not old['step_frame_identity'] or old['substeps']!=sub:continue
        with np.load(inputs[1]) as original:
            if not all(k in original and k in z and np.array_equal(original[k],z[k]) for k in ('turn_tri','rest','tips','fps')):continue
        snap=np.load(inputs[0],mmap_mode='r')
        n=min(len(samples),len(snap))
        if snap.dtype!=samples.dtype or old['samples']!=len(snap):continue
        if n<169 or snap.shape[1:]!=samples.shape[1:]:continue
        same=np.all(samples[:n]==snap[:n],axis=(1,2))
        if not same.all():n=int(np.flatnonzero(~same)[0])
        if n==0:continue
        with notes[1].open(encoding='utf-8-sig') as src:
            data=list(csv.reader(src))[1:]
        assert len(data)==old['samples']
        rows=[[int(v) if j in (0,3,4,7,8) else float(v) for j,v in enumerate(row)] for row in data[:n]]
        assert all(u[0]==i for i,u in enumerate(rows))
        bad={int(i):v for i,v in json.loads(notes[2].read_text('utf8')).items() if int(i)<n}
        print('Verified full-rate common prefix',prior,n,'of',len(samples),flush=True)
        return prior,rows,bad
    return None,[],{}
def panel_edges(tri):
    # Each consecutive triangle pair is one sewn grid cell. Shared diagonals
    # are numerical triangulation edges and not counted as warp/weft strain.
    edges=set()
    for f,g in tri.reshape((-1,2,3)):
        assert len(set(f).intersection(g))==2
        cell=set()
        for a,b,c in [f,g]:
            for u,w in [(a,b),(b,c),(c,a)]:
                e=tuple(sorted((u,w)))
                if e in cell:cell.remove(e)
                else:cell.add(e)
        assert len(cell)==4
        edges.update(cell)
    return np.array(sorted(edges),dtype=int)
def verify(run,override,micro):
    fpath=D/(run+'_result.json')
    summary=json.loads(fpath.read_text('utf-8-sig')) if fpath.exists() else {}
    who=override or summary.get('body',run[:2])
    if override and summary.get('body',override)!=override:raise ValueError('Contradictory body selection')
    z=dict(np.load(D/(run+'.npz')))
    tri=z['turn_tri'] if 'turn_tri' in z else z['tri']
    top=topology(tri)
    body=human(who)
    vb=np.load((B if len(who)==1 else D)/(who+'_body.npz'))
    if 'tips' in z:
        tips=np.array([vb['v'][vb[s][np.argmin(vb['v'][vb[s],2])]] for s in 'RL'])
        assert np.allclose(tips,z['tips'],atol=1e-6,rtol=0)
    segments=panel_edges(tri)
    a,b=segments.T
    def lengths(p):
        x=p[a].astype(np.float64)-p[b]
        return np.sqrt((x*x).sum(axis=1))
    ref=lengths(z['rest'])
    assert np.min(ref)>0.
    frames=z['v'];fps=float(z['fps'])
    samples=frames;sub=1
    if micro:
        samples=np.load(D/(run+'_steps.npy'),mmap_mode='r')
        n=len(frames)
        assert n>=2 and not (len(samples)-1)%(n-1)
        sub=(len(samples)-1)//(n-1)
        assert sub>1 and np.array_equal(samples[::sub],frames)
    t0=time.perf_counter()
    cached,records,defects=prefix(run,who,summary.get('pattern'),z,samples,sub)
    first=len(records)
    print('Checking',run,who,len(samples),'samples',fps*sub,'Hz',flush=True)
    for i,p in enumerate(samples[first:],start=first):
        g,own=geom(p,top)
        cross=g.overlap(body)
        strain=(lengths(p)/ref-1)*100
        peak=int(strain.argmax())
        q99=np.percentile(strain,99)
        records.append([i,round(i/fps/sub,8),round(1+i/sub,6),len(cross),len(own),
                        round(float(strain[peak]),6),round(float(q99),6),int(a[peak]),int(b[peak])])
        if cross or own:
            defects[i]=dict(body_pairs=cross,self_pairs=own)
        if (i+1)%240==0:print(run,i+1,round(time.perf_counter()-t0,1),len(defects),flush=True)
    root=D/(run+('_mesh_micro' if micro else '_mesh_frame'))
    info=dict(run=run,shared_from=cached,shared_samples=first,verified_new=len(samples)-first,who=who,pattern=summary.get('pattern'),frames=len(frames),
              samples=len(samples),fps=fps,substeps=sub,rate_hz=fps*sub,
              step_frame_identity=bool(micro),panel_edges=len(ref),n_defects=len(defects))
    def tag(i):
        return dict(index=i,seconds=records[i][1],frame=records[i][2])
    for j,name in [(3,'body'),(4,'self')]:
        bad=[r for r in records if r[j]]
        info[name]=dict(samples=len(bad),max_pairs=max(r[j] for r in records),total_pairs=sum(r[j] for r in records),
                        first=tag(bad[0][0]) if bad else None,last=tag(bad[-1][0]) if bad else None)
    for j,name in [(5,'strain_pct'),(6,'p99_pct')]:
        row=max(records,key=lambda r:r[j])
        info[name]=dict(value=row[j],**tag(row[0]))
        if j==5:info[name]['edge']=row[7:]
    info['elapsed_s']=round(time.perf_counter()-t0,3)
    report(root.with_suffix('.csv'),['采样序号_从0','时间_s','帧号_从1','衣人相交对','衣物非邻接自交对',
           '最大网格边伸长率_pct','网格边伸长率P99_pct','峰值边顶点A','峰值边顶点B'],records)
    root.with_suffix('.json').write_text(json.dumps(info,indent=2),encoding='utf-8')
    root.with_name(root.name+'_pairs.json').write_text(json.dumps(defects),encoding='utf-8')
    print(info,flush=True)
def main():
    parser=argparse.ArgumentParser()
    parser.add_argument('mode',nargs='?',default='sweep',choices=('static','motion','sweep','legacy'))
    parser.add_argument('runs',nargs='*')
    parser.add_argument('--who')
    parser.add_argument('--micro',action='store_true')
    args=parser.parse_args(sys.argv[sys.argv.index('--')+1:] if '--' in sys.argv else [])
    if args.mode=='static':initial()
    elif args.mode in ('sweep','legacy'):sweep('legacy' if args.mode=='legacy' else 'current')
    else:
        if not args.runs:parser.error('Please specify run name(s) without extension.')
        for run in args.runs:verify(run,args.who,args.micro)
if __name__=='__main__':main()

