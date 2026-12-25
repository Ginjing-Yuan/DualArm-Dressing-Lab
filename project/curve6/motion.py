"""Fixed-plan jacket trials. Run from the project root with Python -B.

    python curve6/motion.py --jobs 6
    python curve6/motion.py --audit-only --jobs 3

gates.json contains one integer per subject. The keys are A through F.
Frame numbers are one-based, zero means the camera never requested a lift.
No image or landmark coordinates are passed to the motion planner.
"""
import argparse
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
from multiprocessing import get_context

for key in ('OMP_NUM_THREADS', 'OPENBLAS_NUM_THREADS', 'MKL_NUM_THREADS'):
    os.environ[key] = '1'
sys.dont_write_bytecode = True
import numpy as np

OUT = Path(__file__).resolve().parent
PROJECT = OUT.parent
OLD = PROJECT / 'predict6'
PREP = PROJECT / 'lead6'
sys.path[:0] = [str(OUT), str(PREP)]
CODES = 'ABCDEF'
FPS = 90
INITIAL = 77
LIMIT = 12.5


def read(path):
    return json.loads(path.read_text(encoding='utf-8-sig'))


def write(path, data):
    temp = path.with_suffix('.json.new')
    temp.write_text(json.dumps(data, ensure_ascii=False, allow_nan=False, indent=2),
                    encoding='utf8')
    temp.replace(path)


def smooth(x):
    x = np.clip(x, 0, 1)
    return x*x*(3.-2*x)


def commands(c, row, trigger):
    """Construct every commanded clamp pose BEFORE running the solver.
    Only preplanned clamp commands and the vision decision are read here.
    The command for the first upward step follows the trigger frame.
    """
    with np.load(OLD / ('pre'+c+'.npz')) as plan:
        approach, yaw = plan['track'], plan['yaw']
    if type(trigger) is not int or (trigger != 0 and not 80 <= trigger <= len(yaw)):
        raise ValueError(f'{c} expected 0 or a one-based gate frame 80–{len(yaw)}')
    if not trigger:
        return approach, yaw
    with np.load(PREP / f'start_{c}{row}.npz') as base:
        path, angle = base['track'], base['yaw']
    tr, rot = list(approach[:trigger]), list(yaw[:trigger])
    delta = tr[-1]-path[97]
    da = rot[-1]-137
    for k in range(1, len(path)-97):
        s = smooth(k/6)*(1-smooth((k-6)/22))
        h = 1-smooth(k/28)
        g = path[k+97]+h*delta
        g[:,0] -= np.array([-1., 1.])*s*9*.001
        g[:,1] += s*15*.001
        tr.append(g)
        rot.append(angle[k+97]+h*da)
    return np.asarray(tr), np.asarray(rot)


def simulate(c, row, tr, rot, trigger):
    """Resume the ordinary 90 Hz cloth dynamics. No hand or ring sensing."""
    import sim6
    f=sim6.deform(c,row)
    # Restore all six transient contact samples per stored frame from the
    # initial state. This avoids distributing six 29 MB dense prefix caches.
    with np.load(sim6.stem(c,row)) as init:
        f.resume(init['initial'],init['initial_vel'])
        path,angle=init['track'],init['yaw']
        rot_initial=sim6.morph(f.p[f.g]-f.tcp[:,None],sim6.patch_rot(f,137))
        frames=[f.p.copy()]
        steps=[f.p[None].copy()]
        for i in range(1,INITIAL):
            f.step(path[i],rot_initial(smooth(i/32)) if i<32 else sim6.patch_rot(f,angle[i]))
            frames.append(f.p.copy())
            steps.append(f.subframes.copy())
        # Check against the frozen checkpoint BEFORE resuming the original run.
        np.testing.assert_array_equal(f.p,init['p'])
        f.resume(init['p'],init['vel'])
    assert len(frames)==INITIAL
    peaks = [100*float((f.length(a)[:f.nmid]/f.coeff[:f.nmid,0]).max()-1)
             for a in frames]
    stop = 'finished' if trigger else 'gate timeout'
    for i in range(INITIAL,len(tr)):
        f.step(tr[i],sim6.patch_rot(f,rot[i]))
        frames.append(f.p.copy())
        steps.append(f.subframes.copy())
        peaks.append(100*sim6.strain(f))
        if not np.isfinite(peaks[-1]):
            raise ArithmeticError(f'{c} cloth solver diverged at {i+1}')
        if peaks[-1] > LIMIT:
            stop = 'stretch'
            break
        if i+1 in (trigger,trigger+55,trigger+110):
            print(c,'completed frame',i+1,'of',len(tr),flush=True)
    n = len(frames)
    np.save(OUT / (c+'_steps.npy'),np.concatenate(steps))
    return dict(v=np.array(frames),track=tr[:n],yaw=rot[:n],rest=f.v,
                g=f.g,turn_tri=f.tri,peaks=np.asarray(peaks)),stop


def evaluate(job, requested, data, stop):
    """Offline outcome scoring. No information is returned to the planner."""
    import sim6
    c,_,row,p,cy,ch = job
    v = data['v']
    n = len(v)
    trigger = requested if requested < n else 0
    prefix = min(requested or n,n)
    with np.load(OLD / ('pre'+c+'.npz')) as prior:
        np.testing.assert_array_equal(v[:prefix],prior['v'][:prefix])
    body = sim6.person(c)
    m = sim6.tx.sleeve_metrics(v,body,sim6.T)
    cov = sim6.tx.coverage(v[-20:],data['turn_tri'],body)
    success = bool(trigger and stop=='finished' and m['threaded'][-20:].all()
                   and (cov==9).all())
    def onset(mask):
        return int(sim6.first(mask)+1)
    arc = np.linalg.norm(np.diff(data['rest'][sim6.front[0,:,0]],axis=0),axis=-1)*1000
    result = dict(name=c,body=c+'2',pattern=c+'L',row=row,
                  grasp_mm=round(float(arc[:row].sum()+arc[row]*.5),3),
                  trajectory=p,origin=[0,-cy,ch],pitch_deg=65.,
                  gate_source='curve6/gates.json',gate_requested=requested,
                  trigger=trigger,frames=n,stop=stop,peak_pct=float(np.max(data['peaks'])),
                  sides=[onset(mask) for mask in m['armhole'].T],
                  entry=onset(m['armhole'].all(1)),thread=onset(m['threaded'].all(1)),
                  exposed=m['exposed'][-20:].all(0).tolist(),
                  margin=m['margin'][-1].tolist(),count=m['sleeve_count'][-1].tolist(),
                  hold_min=cov.min(0).tolist(),success=success,lift_change=[15,9],
                  approach_verified_frames=prefix,
                  motion_source='resumed physics' if requested else 'rerun unlifted approach')
    np.savez(OUT/(c+'.npz'),**data,tips=sim6.tips(body),fps=FPS,body=c+'2',
             count=m['sleeve_count'],threaded=m['threaded'],armhole=m['armhole'])
    write(OUT/(c+'_result.json'),result)
    return result


def run(args):
    job,gate=args
    c,_,row=job[:3]
    tr,rot=commands(c,row,gate)
    data,stop=simulate(c,row,tr,rot,gate)
    result=evaluate(job,gate,data,stop)
    src=None
    # A new run invalidates any previous audit files for this case.
    for suffix in ('_robot.json','_mesh_micro.json','_q.npy','_ik.json','_ik.csv'):
        (OUT/(c+suffix)).unlink(missing_ok=True)
    from motion_audit import auditor
    auditor.ik(c)
    result['ik_from_verified_run']=src
    result['audit_from_verified_run']=src if (OUT/(c+'_robot.json')).exists() else None
    write(OUT/(c+'_result.json'),result)
    print(c,'gate',gate,'stop',stop,'entry',result['entry'],'thread',result['thread'],
          'success',result['success'],'cached checks',result['audit_from_verified_run'],flush=True)


def audit(c):
    rp,mp = OUT/(c+'_robot.json'),OUT/(c+'_mesh_micro.json')
    if not rp.exists() or not mp.exists():
        blender=os.environ.get('BLENDER_EXE') or shutil.which('blender') 
        if not blender:raise FileNotFoundError('Set BLENDER_EXE or add Blender 4.4 to PATH before --audit-only')
        cmd=[blender,'-b','--factory-startup','--threads','1','--python-exit-code','1',
             '-P',str(OUT/'motion_audit.py'),'--',c]
        with (OUT/(c+'_audit.log')).open('wb') as f:
            subprocess.run(cmd,check=True,stdout=f,stderr=subprocess.STDOUT)
    r=read(OUT/(c+'_result.json'))
    m=read(mp)
    cad=read(rp)['row']
    assert m['frames']==cad['frames']==r['frames']
    assert m['who']==cad['body']==r['body']
    print(c,'substeps',m['samples'],'body/self intersections',
          m['body']['samples'],m['self']['samples'],'robot/person',cad['robot_person'],
          'peak strain %',m['strain_pct']['value'],flush=True)


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--jobs',type=int,default=6)
    parser.add_argument('--cases',default=CODES)
    group=parser.add_mutually_exclusive_group()
    group.add_argument('--skip-audits',action='store_true',help='Default: solver and IK, no Blender required')
    group.add_argument('--with-audits',action='store_true',help='Also run the Blender mesh and robot audits')
    group.add_argument('--audit-only',action='store_true')
    args=parser.parse_args()
    if args.jobs<1 or not args.cases or len(set(args.cases))!=len(args.cases) or not set(args.cases)<=set(CODES):
        parser.error('Pass a positive worker count and unique case IDs from A to F.')
    jobs={row[0]:row for row in read(PROJECT/'rig6'/'selected.json')}
    ctx=get_context('spawn')
    if not args.audit_only:
        gates=read(OUT/'gates.json')
        tasks=[(jobs[c],gates[c]) for c in args.cases]
        for job,gate in tasks:
            commands(job[0],job[2],gate)
        tasks.sort(key=lambda x: x[1]==0)
        with ctx.Pool(min(len(tasks),args.jobs)) as pl:
            pl.map(run,tasks)
        print('Motion and IK ready',flush=True)
    if args.audit_only or args.with_audits:
        with ctx.Pool(min(len(args.cases),args.jobs,3)) as pl:
            pl.map(audit,args.cases)
        print('Collision reviews ready',flush=True)


if __name__=='__main__':
    main()

