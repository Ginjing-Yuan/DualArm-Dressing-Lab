"""Render solved F2, A2–E2 worlds with one persistent off-screen OpenGL context.
Use the same host thread for all viewers. Frame indices are zero-based.
Each viewer has independent camera/projection, pose and body buffers.
No old scene or simulation is modified. Regenerate bodies6.npz via extract6.py.
"""
from pathlib import Path
from functools import lru_cache
import sys
import numpy as np

D=Path(__file__).resolve().parent
ROOT=D.parent
if str(ROOT) not in sys.path:sys.path.insert(0,str(ROOT))
_save_bytecode=sys.dont_write_bytecode
try:
    sys.dont_write_bytecode=True
    from sweep.view import View as SingleView
    import nero_fit
finally:
    sys.dont_write_bytecode=_save_bytecode

@lru_cache(maxsize=6)
def body_mesh(subject):
    with np.load(D/'bodies6.npz',allow_pickle=False) as src:
        v=src[subject]
    if v.shape[1]!=10 or not np.all(v[:,9]==-1.) or not np.isfinite(v).all():
        raise ValueError('Invalid avatar mesh '+subject)
    v.setflags(write=False)
    return v

def read_subject(file):
    with np.load(file,allow_pickle=False) as rec:
        x=rec['body'].item() if 'body' in rec.files else file.stem[:1]+'2'
        if isinstance(x,bytes):x=x.decode('ascii')
        x=str(x).strip().upper()
        if len(x)==1:x+='2'
        if len(x)!=2 or x[0] not in 'ABCDEF' or x[1]!='2':
            raise ValueError('Expected a body ID A2 through F2, got '+repr(x))
        tips=rec['tips'].astype(float) if 'tips' in rec.files else None
    return x,tips

# Share the two immutable GPU buffers for full-precision CAD; vertex arrays are
# distinct because they capture the program of each panel.
_CAD={}
class View(SingleView):
    def __init__(self,npz_path,width=840,height=820,q_path=None,angle=12.,elevation=7.,center=(0.,-.47,1.005),span=None):
        self.body,self.tips=read_subject(Path(npz_path))
        self.height_m=float(body_mesh(self.body)[:,2].max())
        self._body_bound=False
        super().__init__(npz_path,width,height,q_path,angle,elevation,center,span)
        if not self._body_bound:raise RuntimeError('Body mesh missing')
    def mesh(self,data,ids=None):
        if data.shape[1]==10 and data[0,9]==-1:
            # The package supplies F2 as a placeholder, never scale or reuse it.
            self._body_bound=True
            data=body_mesh(self.body)
        if ids is not None and data[0,9]==0 and data[:,9].max()==114:
            key=id(self.ctx)
            if key not in _CAD:_CAD[key]=(self.ctx.buffer(data),self.ctx.buffer(ids))
            glb,ind=_CAD[key]
            draw=self.ctx.vertex_array(self.program,[(glb,'3f 3f 3f f','coord','normal','attr','part')],ind)
            depth=self.ctx.vertex_array(self.zprog,[(glb,'3f 24x f','coord','part')],ind)
            self.objects.append((depth,draw))
            return glb
        return super().mesh(data,ids)

if __name__=='__main__':
    import cv2,time
    t=time.monotonic()
    views=[View(ROOT/'fit6'/(s+'2Lb.npz'),488,460,span=2.15,center=(.03,-.46,.94)) for s in 'ABCDEF']
    print('Initial load',round(time.monotonic()-t,3), [(x.body,x.height_m) for x in views])
    t=time.monotonic()
    for sec,frame,cut in [('full',175,False),('cut',79,True)]:
        if cut:
            for view in views:view.set_camera(7.,14.,(0.,-.53,float(view.tips[:,2].mean())+.035),1.20)
        panes=[view.frame(frame,cutaway=cut) for view in views]
        for view,pane in zip(views,panes):
            other=view.frame(frame,cutaway=cut)
            np.testing.assert_array_equal(pane,other)
        result=np.vstack([np.hstack(panes[:3]),np.hstack(panes[3:])])
        cv2.imencode('.jpg',result,[cv2.IMWRITE_JPEG_QUALITY,93])[1].tofile(str(D/('test_view6_'+sec+'.jpg')))
    print('Mean 6-panel render seconds',round((time.monotonic()-t)/4,3))
    for view in views:view.close()
