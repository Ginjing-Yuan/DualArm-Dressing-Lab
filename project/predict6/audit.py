"""Audit the six-body experiment without modifying the source simulator or fit6.

python -B lead6/audit.py ik   A B C
python -B lead6/audit.py mesh A B C
python -B lead6/audit.py cad  A B C

The mesh and cad modes launch Blender in the background, or may be run directly
with blender -b --factory-startup --python-exit-code 1 -P lead6/audit.py -- mesh A.
Mesh checks all captured substeps; CAD uses whole frames. Reports and IK arrays
are written next to the corresponding NAME.npz. Frame counts in collision
reports are discrete observations and do not certify continuous safe motion.
"""
from pathlib import Path
import sys
sys.dont_write_bytecode = True
import argparse
import json
import os
import re
import shutil
import subprocess
import traceback
import numpy as np
ROOT=Path(__file__).resolve().parent
FIT=ROOT.parent/'fit6'
SWEEP=ROOT.parent/'sweep'
sys.path[:0]=[str(FIT),str(SWEEP)]
IN_BLENDER='bpy' in sys.modules or 'bpy' in sys.builtin_module_names

def info(name):
    src=ROOT/(name+'.npz')
    meta=ROOT/(name+'_result.json')
    result=json.loads(meta.read_text('utf-8-sig'))
    body=result['body']
    if not re.fullmatch('[A-F][12]',body):
        raise ValueError(f'{name} invalid body {body!r}')
    with np.load(src,allow_pickle=False) as a:
        if 'body' in a and str(a['body'].item())!=body:
            raise ValueError(f'{name} body metadata mismatch')
        track=a['track']
        if not len(track) or track.shape[1:]!=(2,3) or not np.isfinite(track).all():
            raise ValueError(f'{name} invalid track')
        if int(result.get('frames',len(track)))!=len(track):
            raise ValueError(f'{name} frame count mismatch')
        with np.load(FIT/(body+'_body.npz')) as b:
            tips=np.array([b['v'][b[k][np.argmin(b['v'][b[k],2])]] for k in 'RL'])
            if not np.allclose(tips,a['tips'],rtol=0,atol=1e-6):
                raise ValueError(f'{name} tip mismatch for {body}')
    return src,body,result

def ik(name):
    import solve_ik
    src,body,result=info(name)
    # Passing an absolute output prefix directs the original solver to lead6.
    _,report=solve_ik.run(src,prefix=ROOT/name,refine=True)
    print(name,body,'unmatched patch frames',
          [len(a.get('patch_error_over_1deg_frames',())) for a in report['arms']],flush=True)

def mesh(name):
    import verify_mesh as vm
    src,body,result=info(name)
    # Only the verifier sees this lightweight numpy proxy. Real NumPy and the
    # solver modules are left untouched. Body meshes remain at their old paths.
    class Paths:
        def __getattr__(self,key):
            return getattr(np,key)
        @staticmethod
        def load(file,*args,**kw):
            f=Path(file)
            if f.parent==ROOT and re.fullmatch('[A-F][12]_body.npz',f.name):
                f=FIT/f.name
            return np.load(f,*args,**kw)
    vm.np=Paths()
    vm.D=ROOT
    vm.prefix=lambda *args:(None,[],{})
    with np.load(src) as a:
        n=len(a['track'])
    samples=np.load(ROOT/(name+'_steps.npy'),mmap_mode='r')
    if len(samples)!=1+(n-1)*6 or n<2:
        raise ValueError(f'{name} expected six substeps, got {len(samples)} states for {n} frames')
    del samples
    vm.verify(name,body,True)
    report=json.loads((ROOT/(name+'_mesh_micro.json')).read_text('utf8'))
    print(name,body,'micro samples',report['samples'],'body',report['body']['samples'],
          'self',report['self']['samples'],'peak panel edge %',report['strain_pct']['value'],flush=True)

def cad(name):
    import nero_fit as arm
    src,body,result=info(name)
    qpath=ROOT/(name+'_q.npy')
    ikpath=ROOT/(name+'_ik.json')
    report_ik=json.loads(ikpath.read_text('utf8'))
    if min(ikpath.stat().st_mtime_ns,qpath.stat().st_mtime_ns)<src.stat().st_mtime_ns:
        raise ValueError(f'{name} stale IK, run ik before cad')
    q=np.load(qpath)
    with np.load(src) as a:
        track=a['track'].astype(float)
        fps=float(a['fps'])
    if report_ik['input']!=src.name or q.shape!=(len(track),2,9) or len(q)!=report_ik['frames'] or fps!=report_ik['fps']:
        raise ValueError(f'{name} IK does not match this simulation')
    report=arm.audit(src,arm.patient(body),q,track,fps,report_ik['arms'],arm.WALL_MM,arm.SPACER_MM)
    # The old verifier assumes steady flange orientation in its wording only.
    # The actual transforms are always evaluated using the per-frame angles.
    report['pose_definition']='Reference rotations at 127 deg yaw only. Per-frame tool pose comes from the two sets of slide and joint coordinates. See fk.orientation_source in the arm list.'
    report['pattern']=result['pattern']
    path=ROOT/(name+'_robot.json')
    temp=path.with_suffix('.json.new')
    temp.write_text(json.dumps(report,indent=2,ensure_ascii=False),encoding='utf8')
    temp.replace(path)
    print(name,body,report['row'],flush=True)

def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('mode',choices=['ik','mesh','cad'])
    p.add_argument('runs',nargs='+',help='One or more local case stems or file names')
    argv=sys.argv[sys.argv.index('--')+1:] if IN_BLENDER and '--' in sys.argv else sys.argv[1:]
    args=p.parse_args(argv)
    names=list(dict.fromkeys(n.removesuffix('.npz') for n in args.runs))
    if any(not re.fullmatch('[a-zA-Z0-9_-]+',n) for n in names):
        p.error('Use simple trial names only')
    if not IN_BLENDER and args.mode in ('mesh','cad'):
        blender=os.environ.get('BLENDER_EXE') or shutil.which('blender') 
        if not blender:raise FileNotFoundError('Set BLENDER_EXE before running the Blender audit')
        cmd=[blender,'-b','--factory-startup','--threads','1','--python-exit-code','1',
             '-P',str(Path(__file__).resolve()),'--',args.mode,*names]
        subprocess.run(cmd,check=True)
        return
    failed=[]
    for name in names:
        try:
            print('Checking',args.mode,name,flush=True)
            {'ik':ik,'mesh':mesh,'cad':cad}[args.mode](name)
        except Exception:
            failed.append(name)
            traceback.print_exc()
    if failed:
        raise RuntimeError('Failed '+args.mode+' cases '+', '.join(failed))

if __name__=='__main__':main()
