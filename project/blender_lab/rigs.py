"""Millimetre slide commands and revolute joint curves applied to the original URDF frames."""
from fabric import *
sys.path.append(str(root/'src'))
from model import frame,rotation,ARM,HAND,NERO,AP,FLANGE,SIDE,WRIST,joints,finger_table
from mathutils import Matrix
from xml.etree import ElementTree as ET
import bmesh
cfg=json.loads((root/'platform.json').read_text(encoding='utf8'))
span,rise,low,adapter=[cfg[n]*.001 for n in ['x_travel_mm','z_travel_mm','min_height_mm','adapter_mm']]
mid=low+rise/2
ink='263B51'
coal='17293B'
silver='A8BDCB'
white='E8F1F4'
blue='008394'
amber='E58335'
def mat(hexcode,metal=.15,rough=.38):
    name='Surface '+hexcode
    if name in bpy.data.materials:return bpy.data.materials[name]
    m=bpy.data.materials.new(name)
    m.use_nodes=True
    c=[(x/255)**2.2 for x in bytes.fromhex(hexcode)]+[1.]
    m.diffuse_color=c
    bs=m.node_tree.nodes.get('Principled BSDF')
    bs.inputs['Base Color'].default_value=c
    bs.inputs['Roughness'].default_value=rough
    bs.inputs['Metallic'].default_value=metal
    return m
def attach(o,parent,T):
    o.parent=parent
    o.matrix_basis=Matrix(T.tolist())
    return o
def solid(col,name,me,par,T,color):
    o=bpy.data.objects.new(name,me)
    col.objects.link(o)
    if not me.materials:me.materials.append(mat(color))
    return attach(o,par,T)
def part(col,name,par,sz,xyz,color,cyl=False,rot=None,r=.002):
    me=bpy.data.meshes.new(name)
    bm=bmesh.new()
    if cyl:bmesh.ops.create_cone(bm,cap_ends=True,segments=32,radius1=sz[0]/2,radius2=sz[0]/2,depth=sz[2])
    else:
        bmesh.ops.create_cube(bm,size=1)
        bmesh.ops.scale(bm,vec=sz,verts=bm.verts)
    bm.to_mesh(me)
    bm.free()
    o=solid(col,name,me,par,frame(xyz)@(rot if rot is not None else np.eye(4)),color)
    if r:
        m=o.modifiers.new('圆角','BEVEL')
        m.width=min(r,min(sz)*.18)
        m.segments=3
        m.harden_normals=True
        o.modifiers.new('法线','WEIGHTED_NORMAL')
    return o
stls={}
def stl(col,name,file,par,T,color):
    if file not in stls:
        tri=np.fromfile(file,dtype='3f4,(3,3)f4,u2',offset=84)['f1'].reshape(-1,3)
        v,idx=np.unique(tri,axis=0,return_inverse=True)
        me=bpy.data.meshes.new(file.stem)
        me.from_pydata(v.tolist(),[],idx.reshape(-1,3).tolist())
        me.update()
        me.polygons.foreach_set('use_smooth',np.ones(len(me.polygons),bool))
        me.set_sharp_from_angle(angle=math.radians(26))
        stls[file]=me
    return solid(col,name,stls[file],par,T,color)
def wall():
    g=group('02   壁挂式 XZ 直线模组')
    part(g,'墙面',None,[8,.07,4],[0,.035,1.95],'D9E2E8')
    part(g,'地坪',None,[12,12,.08],[0,0,-.041],'ABBCC6')
    part(g,'踢脚线',None,[8,.025,.095],[0,-.0125,.0475],'768DA0')
    part(g,'安装背板',None,[span+.32,.04,rise+.33],[0,-.02,mid],'B5C7D2',r=.008)
    for s in [-1,1]:
        beam=part(g,'X  |  横梁',None,[span+.29,.068,.094],[0,-.074,mid+s*(rise/2+.095)],ink)
        part(g,'X  |  导轨',beam,[span+.24,.018,.038],[0,-.043,0],silver)
        for d in [-1,1]:
            part(g,'限位',beam,[.042,.038,.096],[d*(span/2+.121),-.049,0],blue)
            part(g,'槽口',beam,[span+.198,.002,.006],[0,-.035,.032*d],coal)
def build_arm(k):
    letter='AB'[k]
    prefix=letter+'  |  '
    col=group(['03   A  ·  NERO + ROH-AP002','04   B  ·  NERO + AGX'][k])
    paint=[blue,amber][k]
    q=ctrl['q'][:,k]
    assert np.all(np.abs(q[:,0])<=span*500) and np.all((q[:,1]>=low*1000)&(q[:,1]<=(low+rise)*1000))
    x=empty(col,prefix+'X')
    key(x,'location',0,q[:,0]*.001)
    column=part(col,prefix+'立柱',x,[.15,.066,rise+.31],[0,-.188,mid],ink)
    for s in [-1,1]:
        part(col,prefix+'横滑块',column,[.192,.029,.102],[0,.0475,s*(rise/2+.095)],paint)
        part(col,prefix+'Z 导轨',column,[.023,.017,rise+.22],[.048*s,-.041,0],silver)
        part(col,prefix+'行程限位',column,[.154,.086,.042],[0,-.008,s*(rise/2+.133)],paint)
    part(col,prefix+'丝杠',column,[.016,.016,rise+.225],[0,-.041,0],silver,True)
    for n in range(round(rise*10)+1):part(col,prefix+'刻度',column,[.011,.002,.002],[.067,-.034,n*.1-rise/2],white,r=0)
    z=empty(col,prefix+'Z')
    z.parent=x
    key(z,'location',2,q[:,1]*.001)
    plate=part(col,prefix+'底座',z,[.19,.03,.188],[0,-.253,0],paint,r=.004)
    part(col,prefix+'安装面',plate,[.15,.012,.156],[0,-.021,0],coal)
    for dx in [-.079,.079]:
        for dz in [-.076,.076]:
            part(col,prefix+'螺栓',plate,[.011,.011,.006],[dx,-.018,dz],silver,True,rotation([1,0,0],math.pi/2))
    def link(parent,n,T,color):
        return stl(col,prefix+'NERO '+n,ARM/'meshes'/(n+'.stl'),parent,T,color)
    prev=link(plate,'base_link',frame([0,-.027,0])@SIDE,coal)
    for j,(_,_,child,T,axis,typ,limits) in enumerate(NERO):
        assert list(axis)==[0,0,1] and typ=='revolute'
        ref=attach(empty(col,prefix+'URDF '+str(j+1)),prev,T)
        joint=empty(col,prefix+'J'+str(j+1))
        joint.parent=ref
        joint.lock_rotation=(True,True,False)
        joint['limits_rad']=list(limits)
        angles=np.radians(q[:,2+j])
        assert angles.min()>=limits[0] and angles.max()<=limits[1]
        key(joint,'rotation_euler',2,angles)
        prev=link(joint,child,frame(),[ink,white,silver,white,silver,ink,coal][j])
    flange=link(prev,'flange',FLANGE,ink)
    if not k:
        ring=part(col,prefix+'转接环',flange,[.05,.05,adapter],[0,0,.012+adapter/2],'DFA441',True)
        def hand(n,par,T,c):
            return stl(col,prefix+'AP '+n,HAND/'meshes_r'/(n+'.STL'),par,T,c)
        chain={'base_link':hand('base_link',ring,frame([0,0,adapter/2])@WRIST,coal)}
        val={'th_root_link':90*.0157}
        for i,(names,rows) in enumerate(finger_table()):
            val.update(zip(names,rows[[45,44,96,96,96][i]]))
        for name,parent,child,T,axis,typ,_ in AP:
            M=T@(frame(axis*val[name]) if typ=='prismatic' else rotation(axis,val[name]))
            c=blue if 'distal' in child else (ink if 'proximal' in child else silver)
            chain[child]=hand(child,chain[parent],M,c)
    else:
        xacro=ARM/'urdf/nero_with_gripper_description.xacro'
        files=ARM.parent/'agx_gripper/meshes'
        js={j[0]:j for j in joints(xacro)}
        base=attach(empty(col,prefix+'AGX'),flange,js['gripper_base_joint'][3])
        org=ET.parse(xacro).find("link[@name='gripper_base']/collision/origin")
        T=frame(np.fromstring(org.get('xyz'),sep=' '))@rotation([0,0,1],float(org.get('rpy').split()[2]))
        stl(col,prefix+'夹爪',files/'gripper_base.stl',base,T,'30465B')
        for i in [1,2]:
            _,_,child,T,axis,_,_=js['gripper_joint'+str(i)]
            stl(col,prefix+'Jaw '+str(i),files/(child+'.stl'),base,T@frame(axis*(.002 if i==1 else -.002)),amber)
    sc=bpy.context.scene
    sc.frame_set(1)
    target=empty(col,prefix+'前襟抓点')
    target.empty_display_type='SPHERE'
    target.empty_display_size=.006
    target.parent=flange
    target.location=flange.matrix_world.inverted()@Vector(ctrl['path'][0,k])
    print(letter,'grip offset',list(target.location),flush=True)
    return target
def build_rigs():
    wall()
    tips=[build_arm(k) for k in range(2)]
    sc=bpy.context.scene
    error=[]
    for i in range(1,end+1):
        sc.frame_set(i)
        tcp=np.array([t.matrix_world.translation[:] for t in tips])
        desired=np.array([[np.interp(i,times,x) for x in point.T] for point in ctrl['path'].transpose(1,0,2)])
        error.append(np.linalg.norm(tcp-desired,axis=1))
    sc.frame_set(1)
    print('FK max mm',np.max(error,axis=0)*1000,flush=True)
    assert np.max(error)<.0004
    return tips
