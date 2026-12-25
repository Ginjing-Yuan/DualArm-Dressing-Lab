"""F2 avatar, animated FL jacket and calibrated NERO CAD. RGB textures, BGR output.
CPU input is the recorded world-space .npz and optional joint rotations in _q.npy.
Rebuild the static mesh cache with Blender and view_extract.py if the F2 avatar changes.
pip install moderngl glcontext numpy opencv-python
"""
from pathlib import Path
import sys
import numpy as np
import cv2
D=Path(__file__).resolve().parent
ROOT=D.parent
for p in [D/'_viewdeps',ROOT/'fit6']:sys.path.insert(0,str(p))
import moderngl as gl

VSH="""#version 330
in vec3 coord,normal,attr;
in float part;
uniform mat4 VP,LIGHT,link[115];
out vec3 N,UVW,P,light;
flat out int code;
void main(){
  code=int(part);
  P=coord; N=normal; UVW=attr;
  if(code>=0) {
    P=(link[code]*vec4(P,1)).xyz;
    N=mat3(link[code])*normal;
  }
  gl_Position=VP*vec4(P,1.);
  light=(LIGHT*vec4(P,1.)).xyz*.5+.5;
}
"""
FSH="""#version 330
uniform sampler2D skin,coat;
uniform sampler2DShadow occlusion;
uniform vec3 eye;
in vec3 N,UVW,P,light;
flat in int code;
out vec4 color;
void main(){
  vec3 n=normalize(N);
  if(dot(n,eye)<0.)n=-n;
  vec3 key=normalize(vec3(-.59,-.96,1.32));
  float k=dot(n,key);
  float shadow=0.;
  for(int j=-2;j<=2;j++)for(int i=-2;i<=2;i++){
    shadow+=texture(occlusion,vec3(light.xy+vec2(i,j)*.0008,light.z-.00135-.00165*(1.-abs(k))))/25.;
  }
  float edge=pow(1.-clamp(dot(n,eye),0.,1.),3.);
  float hemi=.51+.12*n.z+.06*dot(n,normalize(vec3(1.,-.5,.37)));
  float sun=.57*max(k,0.)*shadow;
  float rim=max(0.,dot(n,normalize(vec3(.8,.51,.63))));
  vec3 br=vec3(.97,1.,1.05)*hemi+sun*vec3(1.,.964,.91)+rim*vec3(.18,.22,.29);
  vec3 base=UVW;
  float spec=.06;
  if(code==-1){
    base=texture(skin,vec2(UVW.x,1.-UVW.y)).rgb;
    br+=.065;
    spec=.026;
  }else if(code==-2){
    base=texture(coat,UVW.xy).rgb*1.28;
    if(!gl_FrontFacing && UVW.z<.5)base=vec3(.49,.62,.70);
    spec=.036;
  }else if(code==-3){
    base=vec3(.85,.898,.937);
    br=vec3(.85+.08*P.z+.045*shadow);
    spec=.0;
  }else if(code==-4){
    base=vec3(.744,.807,.85);
    br=vec3(.835+.157*shadow);
    spec=.0;
  }else if(code==-5){
    base=vec3(.212,.878,.741);
    br=vec3(.94+.13*k);
    spec=.045;
  }else{
    if(code<13)br*=.88;
    spec=.16;
  }
  float highlight=pow(max(dot(n,normalize(key+eye)),0.),18.)*shadow;
  color=vec4(clamp((base*br+vec3(.93,.97,1.)*spec*(edge+highlight))*.97+vec3(.013,.019,.025),0.,1.),1.);
}
"""
DEPTH="""#version 330
in vec3 coord;
in float part;
uniform mat4 VP,link[115];
void main(){
  vec4 v=vec4(coord,1.);
  if(part>=0.)v=link[int(part)]*v;
  gl_Position=VP*v;
}
"""
def cam(direction,center,span,hspan):
    axis=np.asarray(direction,float);axis/=np.linalg.norm(axis)
    x=np.cross([0,0,1],axis);x/=np.linalg.norm(x)
    y=np.cross(axis,x)
    T=np.eye(4);T[:3,:3]=[2*x/span,2*y/hspan,-axis*.52]
    T[:3,3]=-T[:3,:3]@center
    return T,axis
def get_image(file,mode):
    return cv2.imdecode(np.fromfile(str(file),np.uint8),mode)
def texture(ctx):
    root=ROOT/'RealHuman/work'
    skin=get_image(root/'30017_w_Vivian_D_8k.jpg',cv2.IMREAD_REDUCED_COLOR_2)
    for s,c in [('05Tshirt',[.063,.28,.32]),('06Pant',[.023,.036,.062])]:
        m=get_image(root/('30017_w_Vivian_'+s+'.jpg'),cv2.IMREAD_REDUCED_GRAYSCALE_2)
        if m.shape!=skin.shape[:2]:m=cv2.resize(m,skin.shape[1::-1],interpolation=cv2.INTER_LINEAR)
        for j,f in enumerate(c[::-1]):
            skin[...,j]=skin[...,j]*(1.-m.astype('f')*((1.-f**.455)/255.))
    coat=get_image(ROOT/'jacket_lab/Twill.jpg',cv2.IMREAD_COLOR)
    ret=[]
    for img in (skin,coat):
        t=ctx.texture(img.shape[1::-1],3,img[...,::-1].copy())
        t.build_mipmaps();t.anisotropy=4
        ret.append(t)
    return ret

# Persist a single off-screen OpenGL context and immutable textures across cases.
_CTX=None
def context():
    global _CTX
    if _CTX is None:
        ctx=gl.create_standalone_context();_CTX=ctx,texture(ctx)
    return _CTX
def _bytes(A):return np.ascontiguousarray(A,'f').tobytes()

class View:
    def __init__(self,npz_path,width=840,height=820,q_path=None,angle=12.,elevation=7.,center=(0.,-.47,1.005),span=None):
        f=Path(npz_path)
        self.width=w=int(width);self.height=h=int(height)
        with np.load(f) as a:
            self.v=a['v'];self.track=a['track'];self.tri=a['turn_tri'].astype('i')
            self.g=a['g'];self.fps=float(a['fps']);self.n=len(self.v)
        self.q=None;self.T=None
        if q_path is None:q_path=f.with_name(f.stem+'_q.npy')
        if q_path is not False and Path(q_path).is_file():
            import nero_fit
            self.q=q=np.load(q_path)[:self.n]
            if q.shape!=(self.n,2,9) or not np.isfinite(q).all():raise ValueError('Invalid NERO trajectories')
            parts=nero_fit.occluders(q,self.fps)
            self.T=np.broadcast_to(np.eye(4,dtype='f'),(self.n,115,4,4)).copy()
            self.T[:,:,:3]=parts.transforms
            for k in (0,1):
                front=np.array([nero_fit.p.fk_tcp(k,row) for row in q[:,k]])+[0,(nero_fit.WALL_MM-nero_fit.SPACER_MM)*.001,0]
                err=np.linalg.norm(front-self.track[:,k],axis=1).max()
                if err>.0003:raise ValueError(('NERO TCP deviation mm',err*1000))
        self.ctx,self.tex=context();ctx=self.ctx
        self.program=ctx.program(vertex_shader=VSH,fragment_shader=FSH)
        self.zprog=ctx.program(vertex_shader=DEPTH,fragment_shader='#version 330\nvoid main(){}')
        self.program['skin']=0;self.program['coat']=1;self.program['occlusion']=2
        self.set_camera(angle,elevation,center,span)
        self.L,_=cam([-.59,-.96,1.32],[0,-.43,1.01],2.95,2.95)
        self.program['LIGHT'].write(_bytes(self.L.T))
        self.zprog['VP'].write(_bytes(self.L.T))
        self.depth=ctx.depth_texture((2048,2048))
        self.depth.repeat_x=False;self.depth.repeat_y=False
        self.shadow=ctx.framebuffer(depth_attachment=self.depth)
        self.work=ctx.simple_framebuffer((w,h),components=4,samples=4)
        self.out=ctx.simple_framebuffer((w,h),components=4)
        self.objects=[]
        with np.load(D/'view_cache.npz') as a:
            self.mesh(a['body'])
            if self.q is not None:self.mesh(a['cad'],a['tri'])
        with np.load(ROOT/'jacket_lab/JacketMesh.npz') as a:
            corners=np.array([[0,1,2],[0,2,3]])
            np.testing.assert_array_equal(a['f'][:,corners].reshape(-1,3),self.tri)
            regions=a['region'];ix={'front':0,'back':1,'sleeve':2,'collar':3}
            blocks=np.array([[ix[s.split('_')[1]],float(s[0]=='L')] for s in regions])
            uv=(a['uv']*[1000,2024]+blocks[:,None]*[1024,2048]+12)/4096.
            self.cloth=np.zeros((self.tri.size,10),'f')
            self.cloth[:,6:8]=uv[:,corners].reshape(-1,2)
            self.cloth[:,8]=np.repeat(blocks[:,0]==3,6)
            self.cloth[:,9]=-2.
            self.sleeve=np.repeat(blocks[:,0]==2,6)
            self.rings=np.stack([a[side+'_armscye'] for side in 'RL'])
        self.buf=self.mesh(self.cloth)
        self.whole=self.objects.pop()
        self.sleeve_buf=self.mesh(self.cloth[self.sleeve])
        self.cut=self.objects.pop()
        ii=np.arange(2*32*8,dtype='i').reshape(2,32,8)
        jj=np.roll(ii,-1,axis=1)
        rim_faces=np.stack([ii,jj,np.roll(jj,-1,axis=2),np.roll(ii,-1,axis=2)],axis=-1)
        self.rim=np.zeros((2*32*8,10),'f')
        self.rim[:,9]=-5.
        self.rim_buf=self.mesh(self.rim,rim_faces[...,[0,1,2,0,2,3]].copy())
        self.outline=self.objects.pop()
        wall=np.array([[-4,.18,-1],[4,.18,-1],[4,.18,4],[-4,.18,4]])
        self.mesh(np.column_stack((wall,np.tile([0,-1,0,0,0,0,-3],(4,1)))).astype('f'),np.array([0,1,2,0,2,3],'i'))
        ground=np.array([[-4,-3,-.001],[4,-3,-.001],[4,.18,-.001],[-4,.18,-.001]])
        self.mesh(np.column_stack((ground,np.tile([0,0,1,0,0,0,-4],(4,1)))).astype('f'),np.array([0,1,2,0,2,3],'i'))
    def mesh(self,data,ids=None):
        glb=self.ctx.buffer(data)
        ind=self.ctx.buffer(ids) if ids is not None else None
        draw=self.ctx.vertex_array(self.program,[(glb,'3f 3f 3f f','coord','normal','attr','part')],ind)
        depth=self.ctx.vertex_array(self.zprog,[(glb,'3f 24x f','coord','part')],ind)
        self.objects.append((depth,draw))
        return glb
    def set_camera(self,angle=12.,elevation=7.,center=(0.,-.47,1.005),span=None):
        """Set an orthographic camera in world metres; span is visible width."""
        angle,elevation=np.deg2rad([angle,elevation])
        extent=span or max(1.79*self.width/self.height,1.66)
        self.M,self.eye=cam([np.sin(angle),-np.cos(angle),np.tan(elevation)],center,extent,extent*self.height/self.width)
        self.program['eye'].value=tuple(self.eye)
        self.program['VP'].write(_bytes(self.M.T))
    def project(self,p):
        p=np.asarray(p)
        return ((p@self.M[:2,:3].T+self.M[:2,3])*[1,-1]+1)*[self.width*.5,self.height*.5]
    def update_rims(self,v):
        # Display-only tube follows the 32 seam vertices in space, including occlusion.
        p=v[self.rings]
        def unit(x):
            return x/np.maximum(np.linalg.norm(x,axis=-1,keepdims=True),1.e-10)
        tangent=unit(np.roll(p,-1,axis=1)-np.roll(p,1,axis=1))
        ell=p-p.mean(1,keepdims=True)
        n=unit(ell-np.sum(ell*tangent,axis=-1,keepdims=True)*tangent)
        m=np.cross(tangent,n)
        angle=(np.arange(8)*np.pi/4).reshape(1,1,-1,1)
        ring=np.cos(angle)*n[:,:,None]+np.sin(angle)*m[:,:,None]
        self.rim[:,:3]=(p[:,:,None]+.0032*ring).reshape(-1,3)
        self.rim[:,3:6]=ring.reshape(-1,3)
        self.rim_buf.write(self.rim)
    def frame(self,i,markers=True,cutaway=False):
        """cutaway hides both front/back panels and collar, retaining only the sleeves.
        The highlighted armhole follows the original seam and never affects motion.
        """
        ctx=self.ctx;ctx.enable_only(gl.DEPTH_TEST)
        tri=self.tri;v=self.v[i]
        p=v[tri]
        norms=np.cross(p[:,1]-p[:,0],p[:,2]-p[:,0])
        vertnorm=np.zeros_like(v)
        for j in range(3):
            vertnorm[:,j]=sum(np.bincount(idx,norms[:,j],minlength=len(v)) for idx in tri.T)
        vertnorm/=np.maximum(np.linalg.norm(vertnorm,axis=1,keepdims=True),1.e-9)
        self.cloth[:,:3]=p.reshape(-1,3)
        self.cloth[:,3:6]=vertnorm[tri.ravel()]
        if cutaway:
            self.sleeve_buf.write(self.cloth[self.sleeve])
            self.update_rims(v)
            visible=self.objects+[self.cut,self.outline]
        else:
            self.buf.write(self.cloth)
            visible=self.objects+[self.whole]
        if self.T is not None:
            tr=_bytes(self.T[i].transpose(0,2,1))
            for prog in (self.program,self.zprog):prog['link'].write(tr)
        self.shadow.use();self.shadow.clear(depth=1.)
        for depth,_ in visible:depth.render()
        self.work.use();self.work.clear(.9,.93,.965,1,depth=1.)
        for j,tex in enumerate(self.tex):tex.use(j)
        self.depth.use(2)
        for _,draw in visible:draw.render()
        ctx.copy_framebuffer(self.out,self.work)
        data=self.out.read(components=4,alignment=1)
        im=np.frombuffer(data,np.uint8).reshape(self.height,self.width,4)[::-1,:,2::-1].copy()
        if markers:
            for x,y in self.project(self.track[i]):
                for r,c in [(11,(42,30,15)),(8,(52,182,255))]:
                    coords=np.rint(np.array([[0,1],[1,0],[0,-1],[-1,0]])*r+[x,y]).astype('i')
                    cv2.fillConvexPoly(im,coords,c,cv2.LINE_AA)
        return im
    def close(self):
        for depth,draw in self.objects+[self.whole,self.cut,self.outline]:
            for obj in (depth,draw):obj.release()
        for obj in (self.shadow,self.depth,self.out,self.work,self.zprog,self.program):obj.release()
if __name__=='__main__':
    import time
    path=Path(sys.argv[1]) if len(sys.argv)>1 else ROOT/'fit6/F2Lb.npz'
    t=time.monotonic()
    viewer=View(path,920,788)
    print('setup',time.monotonic()-t)
    t=time.monotonic()
    for i in [0,viewer.n//3,viewer.n-1]:
        img=viewer.frame(i)
        cv2.imencode('.jpg',img,[cv2.IMWRITE_JPEG_QUALITY,95])[1].tofile(str(D/f'view_{i}.jpg'))
    print('frames',time.monotonic()-t)
