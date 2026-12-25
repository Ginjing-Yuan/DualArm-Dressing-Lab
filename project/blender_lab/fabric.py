"""Blender native Cloth. No point on a sleeve is constrained."""
import bpy, sys, math, json, time
from pathlib import Path
import numpy as np
from mathutils import Vector, Quaternion
from mathutils.bvhtree import BVHTree
D=Path(__file__).resolve().parent
root=D.parent
ctrl=dict(np.load(D/'controls.npz'))
dress=json.loads((root/'school/cardigan.json').read_text('utf8'))
pins=[71,904]
fps=25
end=173
times=1+ctrl['ticks']*fps/200
def group(name):
    g=bpy.data.collections.new(name)
    bpy.context.scene.collection.children.link(g)
    return g
def get_mesh(obj):
    ev=obj.evaluated_get(bpy.context.evaluated_depsgraph_get())
    v=np.empty((len(ev.data.vertices),3),np.float32)
    ev.data.vertices.foreach_get('co',v.ravel())
    mat=np.array(ev.matrix_world)
    return v@mat[:3,:3].T+mat[:3,3]
def init():
    bpy.ops.wm.read_factory_settings(use_empty=True)
    sc=bpy.context.scene
    sc.name='双臂辅助穿衣  |  Blender Cloth'
    sc.render.fps=fps
    sc.frame_start=1
    sc.frame_end=end
    sc.unit_settings.system='METRIC'
    sc.frame_set(1)
    return sc
def human():
    col=group('01   Vivian  ·  人体与骨架')
    with bpy.data.libraries.load(str(root/'RealHuman/Vivian.blend')) as (src,out):
        out.objects=[s for s in src.objects if s.startswith(('Vivian','Teeth','Eyes','上睫毛','束发'))]
    for o in out.objects:
        col.objects.link(o)
        for m in o.modifiers:
            if m.type=='SUBSURF': m.show_render=m.show_viewport=False
    arm=next(o for o in col.objects if o.type=='ARMATURE')
    skin=max((o for o in col.objects if o.type=='MESH'),key=lambda o:len(o.data.vertices))
    update=bpy.context.view_layer.update
    update()
    def rotate(bone,axis,deg,world=False):
        p=arm.pose.bones[bone]
        if world: axis=(arm.matrix_world@p.matrix).to_quaternion().inverted()@Vector(axis)
        rot=p.matrix_basis.to_quaternion()
        p.rotation_mode='QUATERNION'
        p.rotation_quaternion=rot@Quaternion(axis,math.radians(deg))
        update()
    for k,sd in enumerate('RL'):
        for finger,deltas in zip(['Index','Middle','Ring','Pinky'],[(20,32,16),(20,32,16),(21,25,15),(24,31,16)]):
            for n,delta in enumerate(deltas,1):
                rotate(f'{sd}_{finger}{n}',(0,0,1),-delta*.7)
        for n,delta in enumerate([13,7,4],1):rotate(f'{sd}_Thumb{n}',(1,0,0),delta,True)
        rotate(sd+'_UpperArm',(1,0,0),[19.25,16.][k],True)
        rotate(sd+'_UpperArm',(0,1,0),[5.1,-1.85][k],True)
    arm.location.y-=.595
    arm.location.z-=get_mesh(skin)[:,2].min()
    update()
    v=get_mesh(skin)
    err=np.linalg.norm(v-ctrl['body'][:len(v)],axis=1)
    print('Skin max / fraction >1 mm',len(v),err.max(),np.mean(err>.001),flush=True)
    skin.modifiers.new('人体接触  |  Collision','COLLISION')
    skin.collision.thickness_outer=.0045
    skin.collision.thickness_inner=.003
    skin.collision.cloth_friction=5
    skin.collision.use_culling=False
    return skin
def empty(g,name):
    o=bpy.data.objects.new(name,None)
    o.empty_display_size=.025
    g.objects.link(o)
    return o
def key(o,prop,idx,vals):
    for t,val in zip(times,vals):
        getattr(o,prop)[idx]=float(val)
        o.keyframe_insert(data_path=prop,index=idx,frame=float(t))
    for fc in o.animation_data.action.fcurves:
        for kp in fc.keyframe_points: kp.interpolation='LINEAR'
def cloth(targets,q=18,stiff=3.5,bend=.0005,mass=.0005,rest=True,selfdist=.0015,triangles=False):
    sc=bpy.context.scene
    col=group('05   校服  ·  物理网格')
    with bpy.data.libraries.load(str(root/'school/SchoolCardigan.blend')) as (src,out):
        out.objects=['01 | School cardigan']
    o=out.objects[0]
    col.objects.link(o)
    o.name='校服  |  Cloth'
    assert len(o.data.vertices)==len(ctrl['start'])
    if triangles:
        import bmesh
        bm=bmesh.new()
        bm.from_mesh(o.data)
        bmesh.ops.triangulate(bm,faces=list(bm.faces),quad_method='BEAUTY')
        bm.to_mesh(o.data)
        bm.free()
    o.data.vertices.foreach_set('co',np.ascontiguousarray(ctrl['start'],dtype=np.float32).ravel())
    o.data.update()
    if rest:
        o.shape_key_add(name='抓持初态  |  Basis')
        sk=o.shape_key_add(name='校服原版  |  Rest',from_mix=False)
        sk.data.foreach_set('co',np.array(dress['p'][:len(o.data.vertices)],dtype=np.float32).ravel())
        sk.value=0
    sc.frame_set(1)
    bpy.context.view_layer.update()
    for k,t in enumerate(targets):
        hook=o.modifiers.new(('A  |  右前襟','B  |  左前襟')[k],'HOOK')
        hook.object=t
        hook.vertex_indices_set([pins[k]])
        hook.matrix_inverse=t.matrix_world.inverted()@o.matrix_world
        hook.falloff_type='NONE'
        o.vertex_groups.new(name='Armhole '+('R','L')[k]).add(ctrl['rings'][k].tolist(),1.,'REPLACE')
    g=o.vertex_groups.new(name='Pin  |  仅前襟两点')
    g.add(pins,1.,'REPLACE')
    m=o.modifiers.new('柔性校服  |  Cloth','CLOTH')
    s=m.settings
    s.quality=q
    s.mass=mass
    s.air_damping=1.
    s.tension_stiffness=stiff
    s.compression_stiffness=stiff
    s.shear_stiffness=stiff*.4
    s.bending_stiffness=bend
    s.bending_damping=.25
    if mass<=.001:
        s.tension_damping=s.compression_damping=s.shear_damping=.08
        s.bending_damping=.002
        s.air_damping=.15
    s.vertex_group_mass=g.name
    s.pin_stiffness=1.
    if rest:s.rest_shape_key=sk
    c=m.collision_settings
    c.collision_quality=8
    c.use_collision=True
    c.distance_min=.003
    c.use_self_collision=True
    c.self_distance_min=selfdist
    c.self_friction=3
    c.impulse_clamp=.2
    c.self_impulse_clamp=.15
    cache=m.point_cache
    cache.frame_start=1
    cache.frame_end=end
    cache.use_disk_cache=False
    bpy.context.view_layer.objects.active=o
    o.select_set(True)
    return o,m
def tree(o):
    v=get_mesh(o)
    mesh=o.evaluated_get(bpy.context.evaluated_depsgraph_get()).data
    return BVHTree.FromPolygons(v.tolist(),[p.vertices[:] for p in mesh.polygons])
def diagnostic():
    sc=init()
    skin=human()
    g=group('test')
    targets=[]
    for k in range(2):
        t=empty(g,'tip'+str(k))
        for j in range(3):key(t,'location',j,ctrl['path'][:,k,j])
        targets.append(t)
    kw=dict(zip(('mass','stiff','bend','selfdist','q'),map(float,sys.argv[sys.argv.index('--')+1:]))) if '--' in sys.argv else {}
    kw['q']=int(kw.get('q',16))
    kw['triangles']=len(sys.argv[sys.argv.index('--')+1:])>5 if '--' in sys.argv else False
    o,m=cloth(targets,**kw)
    edges=np.array([e.vertices[:] for e in o.data.edges])
    lengths=lambda v:np.linalg.norm(v[edges[:,0]]-v[edges[:,1]],axis=1)
    natural=lengths(np.array(dress['p']))
    print('Solver',kw,m.settings.mass,flush=True)
    bvh=tree(skin)
    start=time.time()
    runs=[]
    for i in range(1,end+1):
        sc.frame_set(i)
        p=get_mesh(o)
        runs.append(p)
        if i<=5 or i%10==0 or i==end:
            r=p[ctrl['rings']]
            ratio=lengths(p)/natural
            delta=p[pins]-np.array([t.matrix_world.translation[:] for t in targets])
            print(i,round(time.time()-start,1),'pins',round(np.linalg.norm(delta)*1000,3),'max/p99',np.round([ratio.max(),np.percentile(ratio,99)],2),'min',round(p[:,2].min(),3),'rim y,z',np.round(r[:, :,1:].mean(axis=1).ravel(),3),'cross',len(tree(o).overlap(bvh)),flush=True)
    np.save(D/('test'+str(kw.get('mass',''))+'.npy'),runs)
if __name__=='__main__':diagnostic()
