"""Use original twill model. Change stress-free pattern, regenerate rest lengths and gravity drape."""
from cases import *
from textile import material,f32,i32,C,ptr
from stereo import StereoRig
from robot_geometry import RobotGeometry
import time
def subject_setup(f,b):
    f.b=b
    v=f32(b['v']);tri=i32(b['tri'])
    f.lib.sdf(ptr(v),ptr(tri),len(tri))
    a=np.arange(168);z=(a+.5)/84-1;theta=a*np.pi*(np.sqrt(5)-1)
    dirs=f32(np.column_stack([np.cos(theta)*np.sqrt(1-z*z),np.sin(theta)*np.sqrt(1-z*z),z]))
    for s in 'RL':
        pts=f32(v[b[s]])
        bnd=f32((pts@dirs.T).max(0))
        f.lib.hull(ptr(dirs),ptr(bnd),len(dirs),ptr(pts),len(pts))
def membrane(size):
    f,_=material(CFG)
    f.v=grade(size)
    f.coeff[:,0]=f.length(f.v)
    f.off=f.v[f.g]-f.v[f.g].mean(1,keepdims=True)
    f.off=f.rotated()
    return f
def prep(size):
    f=membrane(size)
    # During preparation the mannequin is absent. Prepare one identical drape per size.
    dummy=f32(np.zeros((3,3)));faces=i32(np.zeros((1,3)))
    f.lib.sdf(ptr(dummy),ptr(faces),0)
    prev=np.load(W/'TwillC_drape.npz')
    f.resume(prev['p'],prev['vel'])
    old=prev['off'];start=f.tcp.copy()
    goal=start.copy();goal[:,0]=[-.40,.40]
    from_shape=np.load(W/'Twill120.npz')['rest']
    a=f.length(from_shape);b=f.length(f.v)
    for i in range(72):
        t=smooth((i+1)/42)
        f.coeff[:,0]=a*(1.-t)+b*t
        f.step(start+(goal-start)*smooth((i+1)/25),old+(f.off-old)*t)
        if (i+1)%12==0:tx.inspect(f,i+1)
    p,vel=f.snapshot()
    np.savez(D/(size+'_drape.npz'),p=p,vel=vel,off=f.off,tcp=goal,tri=f.tri)
    print('Bounds',p.min(0),p.max(0),flush=True)
def init(code):
    b=body(code[0]);f=membrane(code[1]);subject_setup(f,b)
    dr=np.load(D/(code[1]+'_drape.npz'));dz=subject(code[0])['dz_mm']*.001
    p=dr['p'].copy();p[:,2]+=dz
    p[:,1]+=.145
    f.resume(p,dr['vel']);f.off=dr['off']
    # Initialize with the patient present. Only the two grasp patches are driven.
    # No overlaps at this free pose, verified by drape_check.py for all 18.
    target=dr['tcp'].copy();target[:,2]+=dz
    for j in range(43):
        f.step(target+[0,.145*(1.-smooth((j+1)/34)),0],f.off)
        if (j+1)%20==0:f.debug(-43+j)
    return f,dz
def hardware(dz):
    q=np.load(W/'Twill120_q.npy');path=np.load(W/'Twill120.npz')['track']
    d=(1-smooth(np.arange(len(q))/26))[:,None]*[.04,-.04]
    q[:,:,0]+=d*1000;q[:,:,1]+=dz*1000
    path[:,:,0]+=d;path[:,:,2]+=dz
    assert abs(q[:,:,0]).max()<750 and q[:,:,1].min()>=500 and q[:,:,1].max()<=1700
    geo=RobotGeometry(W/'pilot0_occlusion.npz')
    for k,(i,j,l) in enumerate([(13,34,76),(76,97,115)]):
        geo.transforms[:,i:l,0,3]+=d[:,k,None]
        geo.transforms[:,j:l,2,3]+=dz
    return path,q,geo
def optics(f):
    s=StereoRig(view='overhead',baseline=.12,sigma_px=.25,seed=11,cloth_tri=f.tri)
    v=f.b['v'];s.wrists=v[s.wrist_ids];s.wrist_offset=s.wrists-f.b['j'][:,2]
    s._human=[(s._screen(v,i),*s._human[i][1:]) for i in range(2)]
    return s
if __name__=='__main__':prep(sys.argv[1])
