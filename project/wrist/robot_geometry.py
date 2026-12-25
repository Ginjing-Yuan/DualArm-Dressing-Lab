"""Read FK occluders in plain Python or export them once from Blender.

    blender -b --factory-startup --python robot_geometry.py -- pilot0.npz
    geo = RobotGeometry("pilot0_occlusion.npz")
    xyz_m, faces = geo[0]

Geometry is indexed from zero. Coordinates are world metres. Each CAD part is
enclosed independently by supporting planes. Concavities within a rigid part
can shadow more than the real CAD surface. No wall, floor, patient or clothing.
"""
import sys
from pathlib import Path
import numpy as np

D = Path(__file__).resolve().parent


class RobotGeometry:
    def __init__(self,path):
        path = Path(path)
        if not path.is_file():path = D/path.name
        with np.load(path,allow_pickle=False) as data:
            self.local = data['local']
            self.tri = data['tri']
            self.transforms = data['transforms']
            self.names = data['names'].tolist()
            self.start = data['offsets']
            self.fps = float(data['fps'])
        self._ids = np.repeat(np.arange(len(self.names)),np.diff(self.start))

    def __len__(self):
        return len(self.transforms)

    def __getitem__(self,i):
        if not isinstance(i,(int,np.integer)):raise TypeError('Expected a zero-based frame number')
        T = self.transforms[i,self._ids]
        return np.einsum('ijk,ik->ij',T,self.local),self.tri


def hull(v):
    import bmesh
    bm = bmesh.new()
    try:
        points = [bm.verts.new(tuple(p)) for p in v]
        bmesh.ops.convex_hull(bm,input=points,use_existing_faces=False)
        bmesh.ops.triangulate(bm,faces=list(bm.faces))
        bm.verts.index_update()
        xyz = np.array([p.co[:] for p in bm.verts])
        t = np.array([[v.index for v in f.verts] for f in bm.faces])
        unique,idx = np.unique(t.ravel(),return_inverse=True)
        return xyz[unique],idx.reshape(-1,3)
    finally:
        bm.free()


def directions():
    d = np.indices((5,5,5)).reshape(3,-1).T-2
    d = d[np.any(d!=0,axis=1)]
    return np.unique(np.round(d/np.linalg.norm(d,axis=1)[:,None],8),axis=0)


def simplified(v,dirs):
    """Dual hull of support halfspaces. Use a box if the surface is ill-conditioned."""
    c = v.mean(0)
    try:
        # Normalise locally to keep polar vertices well-conditioned.
        size = np.maximum(np.ptp(v,axis=0),1.e-5)
        p = (v-c)/size
        h = (p@dirs.T).max(0)+1.e-4
        dual,t = hull(dirs/h[:,None])
        a,b,d = dual[t].transpose(1,0,2)
        normals = np.cross(b-a,d-a)
        height = np.sum(normals*a,axis=1)
        good = np.abs(height)>1.e-8
        xyz = np.unique(np.round(normals[good]/height[good,None],6),axis=0)
        u,f = hull(xyz)
        a,b,d = u[f].transpose(1,0,2)
        normals = np.cross(b-a,d-a)
        bound = np.sum(normals*a,axis=1)
        if len(f)<4 or (abs(bound)<1.e-11).any():raise ValueError('degenerate')
        # Confirm that every original vertex lies within the exported polytope.
        alpha = max(1.,float((p@(normals/bound[:,None]).T).max()))
        if not np.isfinite(alpha) or alpha>1.04:raise ValueError('invalid hull')
        return c+u*size*(alpha+1.e-5),f,False
    except (RuntimeError,ValueError,IndexError,ZeroDivisionError):
        vertices = np.indices((2,2,2)).reshape(3,-1).T
        u,f = hull(vertices*1.)
        return v.min(0)+u*np.ptp(v,axis=0),f,True


def export(path):
    import bpy
    sys.path.insert(0,str(D.parent/'roundtrip'))
    from robot_pair import build_robots
    from tool_check import mesh_data
    path = Path(path)
    if not path.is_file():path = D/path.name
    with np.load(path) as data:track,fps = data['track'],float(data['fps'])
    base = path.with_suffix('')
    q = np.load(str(base)+'_q.npy')
    bpy.ops.wm.read_factory_settings(use_empty=True)
    tips,_ = build_robots(q,track,1.)
    scene = bpy.context.scene
    parts = [x for x in scene.objects if x.type=='MESH' and not x.name.startswith(('墙面','地坪','踢脚线'))]
    offsets = [0]
    vertices,triangles = [],[]
    boxes = []
    known = {}
    dirs = directions()
    for obj in parts:
        if obj.data not in known:
            v,f = mesh_data(obj.data)
            known[obj.data] = simplified(v,dirs) if len(v)>100 else (v,f,False)
        v,f,box = known[obj.data]
        if box:boxes.append(obj.name)
        vertices.append(v)
        triangles.append(f+offsets[-1])
        offsets.append(offsets[-1]+len(v))
    local = np.column_stack([np.vstack(vertices),np.ones(offsets[-1])]).astype('f')
    tri = np.vstack(triangles).astype('i')
    mats = np.empty((len(q),len(parts),3,4),'f')
    maxerr = 0.
    for i in range(len(q)):
        scene.frame_set(i+1)
        mats[i] = np.array([o.matrix_world[:] for o in parts])[:,:3]
        tcp = np.array([o.matrix_world.translation[:] for o in tips])
        maxerr = max(maxerr,float(np.linalg.norm(tcp-track[i],axis=1).max()))
    if maxerr>1.e-5:raise ValueError(('TCP mismatch',maxerr))
    out = Path(str(base)+'_occlusion.npz')
    np.savez(out,local=local,tri=tri,transforms=mats,names=np.array([o.name for o in parts]),
             offsets=np.array(offsets),fps=fps,box_fallback=np.array(boxes,dtype='U'))
    geom = RobotGeometry(out)
    test,_ = geom[len(geom)-1]
    assert test.shape==(len(local),3) and np.isfinite(test).all() and tri.max()<len(local)
    print(out.name,len(parts),'parts',len(local),'vertices',len(tri),'triangles',len(q),'frames',
          'box fallback',boxes,'TCP error mm',maxerr*1000,flush=True)


if __name__=='__main__':
    for arg in sys.argv[sys.argv.index('--')+1:]:
        export(arg)
