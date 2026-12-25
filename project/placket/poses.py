from pathlib import Path
import sys
D=Path(__file__).resolve().parent
sys.path[:0]=[str(D.parent/'src'),str(D.parent/'school')]
from model import *
def solve(k,mm,tilt,lean,side,yaw=0,seed=None):
    """Solve wrist orientation, distance to wall and lateral reach. X and Z travel absorb translation."""
    seed0=([0,-28,0,88,0,0,28] if k==1 else [0,-32,0,103,90,17,0])
    q=np.radians(seed if seed is not None else seed0)
    R=rotation([0,1,0],np.radians(lean))@rotation([1,0,0],np.radians(tilt))
    R=R[:3,:3]@rotation([0,0,1],np.radians(yaw))[:3,:3]@(np.array([[0,-1,0],[-1,0,0],[0,0,-1]]) if k==1 else np.diag([-1,1,-1]))
    off=([-.066,-.027,.124] if k==1 else [0,0,.144])+[1]
    lo,hi=np.radians(np.array([np.degrees(j[-1]) for j in NERO])).T
    lo,hi=np.radians(np.ceil(np.degrees(lo))+.03),np.radians(np.floor(np.degrees(hi))-.03)
    def residual(q):
        T=fk(q)['flange']
        xyz=(T@off)[:3]+[0,-.28,0]
        return np.r_[(T[:3,:3]-R).flatten(),(xyz[0]-side)*4,(xyz[1]+mm*.001)*4],xyz
    for _ in range(55):
        r,xyz=residual(q)
        if np.linalg.norm(r)<1.e-7:break
        J=np.array([(residual(q+e)[0]-r)*1.e5 for e in np.eye(7)*1.e-5]).T
        dq=np.linalg.solve(J.T@J+np.eye(7)*.001,-J.T@r)
        q=np.clip(q+dq/max(1,np.linalg.norm(dq)/.3),lo,hi)
    r,xyz=residual(q)
    return np.linalg.norm(r),[xyz[0],xyz[2],*np.degrees(q)]
