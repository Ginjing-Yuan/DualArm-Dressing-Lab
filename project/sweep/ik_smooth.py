"""Optional refinement of the first seconds of an exact IK trajectory.
Small bounded QPs in the three-dimensional redundant subspace per pose.
Requires daqp, with wheel installable locally under sweep/_ikdeps.
"""
import sys
import numpy as np
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parent/'_ikdeps'))
import daqp
from solve_ik import LO,HI,SCALE,batch_fk,project,angle,p,LENGTH,nf

def improve(k,q,path,R,fps,n=43,verbose=False):
    n=min(n,len(q)-1)
    if n<3:return q
    baseline=q[:n+1]/SCALE; best=baseline.copy();sol=baseline.copy()
    value=nf.score(q[:n+1],fps)
    root=np.eye(n)
    for it in range(18):
        xyz,T,J=batch_fk(k,sol[:n])
        N=np.linalg.svd(J,full_matrices=True)[-1][:,6:,:].swapaxes(1,2)
        basis=np.zeros((n+1,9,n*3+1))
        basis[:n,:,:-1]=np.einsum('ijk,il->ijlk',N,root).reshape(n,9,n*3)
        # Bounded changes of configuration, with coupled velocity constraints.
        trust=.18
        A=basis[:-1].reshape(-1,n*3+1)
        hi=np.minimum(trust,HI-sol[:-1]).ravel()
        lo=np.maximum(-trust,LO-sol[:-1]).ravel()
        vel=np.diff(sol,axis=0)
        B=np.diff(basis,axis=0)
        rate_scale=fps/p.VMAX
        Bj=(B[:,2:,:]*rate_scale[None,:,None]).reshape(-1,n*3+1)
        v=(vel[:,2:]*rate_scale).ravel()
        C=np.vstack((Bj,-Bj))
        C[:,-1]=-1.
        d=np.r_[.976-v,.976+v]
        mat=np.vstack((A,C))
        high=np.r_[hi,d]
        low=np.r_[lo,np.full(len(d),-1e6)]
        # Keep actuators smooth, stay near the existing branch, penalize speed excess.
        Ba=np.diff(B,axis=0).reshape(-1,n*3+1)
        Bs=B.reshape(-1,n*3+1)
        H=1.2*np.eye(n*3+1)+20*Bs.T@Bs+130*Ba.T@Ba
        H[-1,-1]=3000
        f=20*Bs.T@vel.ravel()+130*Ba.T@np.diff(vel,axis=0).ravel()+.12*A.T@(sol[:n]-baseline[:n]).ravel()
        u,_,ef,_=daqp.solve(H,f,mat,high,low)
        if ef<1:
            if verbose:print('qp infeasible',ef)
            break
        step=(A@u).reshape(n,9)
        proposed=sol.copy()
        proposed[:-1]=project(k,sol[:-1]+step,path[:n],R[:n],20)
        x,Rtest,_=batch_fk(k,proposed[:-1])
        if np.max(np.linalg.norm(x-path[:n],axis=1))>1e-6 or np.max(angle(Rtest,R[:n]))>.001:break
        new=nf.score(proposed*SCALE,fps)
        if verbose:print(it,new,u[-1],np.linalg.norm(step))
        if new<value:
            best=proposed.copy();value=new
        sol=proposed
        if new<.986 or np.linalg.norm(step)<.001:break
    out=q.copy();out[:n]=best[:n]*SCALE
    return out

