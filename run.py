"""Portable, local-only entry point. Includes no interface to real robots."""
from pathlib import Path
import argparse,sys,os,hashlib,subprocess,json,struct
ROOT=Path(__file__).resolve().parent
P=ROOT/'project'
C=P/'curve6'
def cmd(name,*args):
    print(">>",name,*args,flush=True)
    subprocess.run([sys.executable,'-X','utf8','-B',str(C/(name+'.py')),*map(str,args)],cwd=P,check=True)
def digest(f):
    with f.open('rb') as x:return hashlib.file_digest(x,'sha256').hexdigest()
def main():
    a=argparse.ArgumentParser(description=__doc__)
    a.add_argument('task',default='verify',nargs='?',choices=['check','integrity','verify','control','physics','score','video','noise','audit','all'])
    a.add_argument('--jobs',type=int,default=2)
    o=a.parse_args()
    if o.task=='integrity':
        n=0
        for line in (ROOT/'MANIFEST.sha256').read_text(encoding='utf8').splitlines():
            sha,name=line.split('  ',1);f=ROOT/name
            if not f.exists() or digest(f)!=sha:raise SystemExit('File changed or missing: '+name)
            n+=1
        print('All release files match:',n);return
    if sys.version_info[:2]!=(3,12) or sys.platform!='win32' or struct.calcsize('P')!=8:raise SystemExit('Requires 64-bit Windows and 64-bit CPython 3.12')
    for d in ('pixel6/photos','pixel6/calibration','sweep/_ikdeps','build/movie_tools'):
        if not (P/d).is_dir():raise SystemExit('Extract the full release archive first. Missing: '+d)
    os.environ['OPENBLAS_NUM_THREADS']='1';os.environ['OMP_NUM_THREADS']='1'
    if o.task=='check':
        import numpy,cv2,PIL
        for name in ('sweep/_ikdeps','sweep/_viewdeps','build/movie_tools'):sys.path.insert(0,str(P/name))
        import daqp,moderngl,imageio_ffmpeg
        assert len(list((P/'pixel6/photos').glob('*/*.png')))==454
        assert len(list((P/'pixel6/calibration').glob('*/*.png')))==156
        print('Environment OK',numpy.__version__,cv2.__version__,PIL.__version__);return
    if o.task in ('control','all'):cmd('controller')
    if o.task in ('verify','all'):cmd('verify')
    if o.task in ('physics','all'):cmd('motion','--jobs',o.jobs)
    if o.task in ('physics','score','all'):cmd('score')
    if o.task=='noise':cmd('sensitivity')
    if o.task=='audit':cmd('motion','--audit-only','--jobs',o.jobs)
    if o.task in ('video','all'):
        cmd('movie');cmd('verify','--video')
    print('Finished:',o.task)
if __name__=='__main__':main()
