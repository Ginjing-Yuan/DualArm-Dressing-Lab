"""Rectified stereo marker triangulation and synthetic observability testing.

    from stereo import StereoRig, NAMES
    rig = StereoRig(sigma_px=0.25, seed=11)
    packet = rig.observe(v)               # SYNTHETIC ONLY. v is a jacket mesh in m.
    packet = rig.detect(left, right)      # real rectified BGR frames require OpenCV
    packet = rig.triangulate(uv)          # pre-identified correspondences, L/R pixels

Packets contain uv[M,2,2], xyz[M,3] (world metres), ok[M], reason[M].
The simulation uses point-target centre visibility and ideal coloured discs.
There is no recognition of unmarked anatomy, no automatic tracking of folds,
and no recovery of a hidden shoulder from a different material landmark.
"""
import ctypes as C
from pathlib import Path
import numpy as np

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
NAMES = ('wrist_R', 'wrist_L', 'shoulder_R', 'shoulder_L', 'arc_R', 'arc_L')
BLOCK = ('clear', 'hand', 'other_body', 'cloth', 'extra', 'outside', 'merged')
COLORS_BGR = np.array([[0,255,255],[255,255,0],[0,0,255],[0,255,0],[255,0,255],[255,0,0]],dtype=np.uint8)
WRIST_IDS = (18900,10453)  # visible front surface, not the internal bone centre
REAR_WRIST_IDS=(18914,10477)
OVERHEAD_WRIST_IDS=(18875,20516)
DEFAULT_ARC = 2
VIEWS = {'front':(0.,-2.08,.865), 'lower':(0.,-1.93,.27),
         'upper':(0.,-1.93,1.47), 'ceiling':(0.,-.1995277335,2.4422116295),
         'overhead':(0.,-.355,2.20),'front45':(0.,-1.5206601718,2.0256601718)}

try:
    _lib = C.CDLL(str(HERE/'visibility.dll'))
    _cast = _lib.cast_centres
    _cast.argtypes = [C.c_void_p]*3+[C.c_int, C.c_void_p, C.c_int, C.c_void_p, C.c_void_p]
    _cast.restype = None
except (OSError, AttributeError):
    _cast = None


def _occlude(vertices, tri, labels, targets, nearest, why):
    """Mutate a per-target nearest-depth buffer, accelerated when available."""
    if _cast is not None:
        _cast(vertices.ctypes.data,tri.ctypes.data,labels.ctypes.data,len(tri),
              targets.ctypes.data,len(targets),nearest.ctypes.data,why.ctypes.data)
        return
    # NumPy fallback for platforms without the Windows helper.
    a,b,c = vertices[tri].transpose(1,0,2)
    u,w = (b[:,:2]-a[:,:2]).T
    r,s = (c[:,:2]-a[:,:2]).T
    d = u*s-w*r
    valid = np.abs(d)>1.e-18
    den = np.where(valid,d,1.)
    for j,point in enumerate(targets):
        x,y = (point[:2]-a[:,:2]).T
        f,g=(x*s-y*r)/den,(u*y-w*x)/den
        keep=valid & (f>=0) & (g>=0) & (f+g<=1.)
        if not keep.any():
            continue
        inv=((1-f-g)/a[:,2]+f/b[:,2]+g/c[:,2])
        idx=np.argmax(np.where(keep,inv,-1.))
        z=1./inv[idx]
        if z<nearest[j]:
            nearest[j],why[j]=z,labels[idx]


def _unit(vector):
    length = np.linalg.norm(vector)
    if length < 1e-10:
        raise ValueError('Degenerate stereo basis')
    return vector / length


def calibrate_wrists(packets, min_count=5, max_spread_mm=8.):
    """Summarize a *known static* interval. Never changes any live measurement.

    Each median describes a skin marker, not a joint centre. Reject unstable
    or scant samples. Callers must not treat this record as live wrist data.
    """
    packets=list(packets)
    estimate=np.full((2,3),np.nan)
    spread=np.full(2,np.nan)
    count=np.zeros(2,int)
    for k in range(2):
        data=np.asarray([p['xyz'][k] for p in packets if p['ok'][k] and np.isfinite(p['xyz'][k]).all()])
        count[k]=len(data)
        if count[k]<max(1,min_count):
            continue
        median=np.median(data,axis=0)
        spread[k]=np.percentile(np.linalg.norm(data-median,axis=1)*1000,95)
        if spread[k]<=max_spread_mm:
            estimate[k]=median
    return dict(xyz=estimate,ok=np.isfinite(estimate).all(1),count=count,
                p95_mm=spread,source='fixed_wrist_reference')


class StereoRig:
    def __init__(self, sigma_px=.25, seed=11, view='front', arc=DEFAULT_ARC, *,
                 origin=None, target=None, baseline=None, focal=1500.,
                 resolution=(1600,960), principal=None, vertical_tol_px=1.5,
                 range_m=(.35,3.5), marker_radius=.0045, endpoint_tol=.0002,
                 cloth_tri=None, wrist_ids=None):
        if target is None:
            target=(0.,-.46,.965) if view in ('overhead','ceiling','front45') else (0.,-.55,.855)
        if baseline is None:
            baseline=.15 if view=='overhead' else .22
        if wrist_ids is None:
            wrist_ids={'overhead':OVERHEAD_WRIST_IDS,'ceiling':REAR_WRIST_IDS}.get(view,WRIST_IDS)
        self.origin = np.asarray(origin if origin is not None else VIEWS[view],float)
        self.target = np.asarray(target,float)
        forward = _unit(self.target-self.origin)
        right = _unit(np.cross(forward, [0.,0.,1.]))
        self.R = np.stack([right,np.cross(forward,right),forward])
        self.baseline = float(baseline)
        self.C = self.origin+np.array([-.5,.5])[:,None]*self.baseline*right
        self.f = float(focal)
        self.width, self.height = map(int,resolution)
        self.c = np.asarray(principal if principal is not None else
                            ((self.width-1)*.5,(self.height-1)*.5),float)
        self.sigma_px = float(sigma_px)
        self.rng = np.random.default_rng(seed)
        self.tol = float(vertical_tol_px)
        self.range = tuple(map(float,range_m))
        self.radius = float(marker_radius)
        self.eps = float(endpoint_tol)
        if min(self.f,self.baseline,self.width,self.height,self.radius)<=0 or self.sigma_px<0:
            raise ValueError('Invalid camera or marker parameters')
        with np.load(ROOT/'standing_lab'/'patient.npz') as z:
            human,tri = z['v'],np.ascontiguousarray(z['tri'],np.int32)
            self.wrist_ids = np.asarray(wrist_ids,dtype=int)
            if not all(i in z[s] for i,s in zip(self.wrist_ids,'RL')):
                raise ValueError('Wrist landmarks must be on the corresponding hands.')
            self.wrists = human[self.wrist_ids].copy()
            self.wrist_offset = self.wrists-z['j'][:,2]
            ids = np.zeros(len(human),bool)
            ids[np.r_[z['R'],z['L']]] = True
            labels = np.where(ids[tri].any(1),1,2).astype(np.int32)
            self._human = [(self._screen(human,j),tri,labels) for j in range(2)]
        with np.load(ROOT/'jacket_lab/JacketMesh.npz') as z:
            a = np.broadcast_to(np.asarray(arc,int), (2,))
            if not np.all((a>0)&(a<16)):
                raise ValueError('Alternate point must lie on the front armhole arc.')
            self.armholes = np.stack([z[s+'_armscye'] for s in 'RL'])
            self.cloth_ids = np.r_[self.armholes[:,0], self.armholes[np.arange(2),a]]
            fixed = z['f'][:,[[0,1,2],[0,2,3]]].reshape(-1,3)
            self.tri = np.ascontiguousarray(fixed if cloth_tri is None else cloth_tri,np.int32)
            self.labels = np.full(len(self.tri),3,np.int32)
            self.nv = len(z['v'])
            if self.tri.ndim!=2 or self.tri.shape[1]!=3 or self.tri.min()<0 or self.tri.max()>=self.nv:
                raise ValueError('Invalid cloth triangle indices.')

    def calibration(self):
        return dict(resolution_px=[self.width,self.height], baseline_m=self.baseline,
                    K=[[self.f,0.,float(self.c[0])],[0.,self.f,float(self.c[1])],[0.,0.,1.]],
                    world_to_camera_rotation=self.R.tolist(), camera_centres_world_m=self.C.tolist(),
                    rectified=True, distortion='none assumed, input must already be rectified',
                    projected_jitter_px=self.sigma_px, max_vertical_residual_px=self.tol,
                    accepted_depth_m=self.range, virtual_marker_diameter_mm=self.radius*2000.,
                    endpoint_tolerance_mm=self.eps*1000., names=NAMES, colors_bgr=COLORS_BGR.tolist(),
                    wrist_vertex_ids=self.wrist_ids.tolist(), cloth_vertex_ids=self.cloth_ids.tolist(),
                    skin_minus_wrist_bone_m=self.wrist_offset.tolist())

    def _screen(self, p, eye):
        a=np.ascontiguousarray((np.asarray(p,float)-self.C[eye])@self.R.T)
        if not np.isfinite(a).all() or (a[:,2]<=.0001).any():
            raise ValueError('Input mesh must be finite and in front of both camera planes.')
        a[:,:2]/=a[:,2,None]
        return a

    def truth(self,v):
        """Only used to render the simulation and score reconstruction errors."""
        return np.vstack([self.wrists,np.asarray(v)[self.cloth_ids]])

    def visibility(self,v,extra=None,*,targets=None):
        """Synthetic line-of-sight test. Do not feed these coordinates to a controller."""
        q=self.truth(v) if targets is None else np.asarray(targets,float)
        if v.shape!=(self.nv,3):
            raise ValueError('Expected single jacket mesh in world metres.')
        out=np.empty((len(q),2,3))
        mask=np.zeros((len(q),2),np.int32)
        if extra is not None:
            ev,et=extra
            et=np.ascontiguousarray(et,np.int32)
            if et.ndim!=2 or et.shape[1]!=3 or (et<0).any() or (et>=len(ev)).any():
                raise ValueError('Invalid extra occluder triangles.')
            el=np.full(len(et),4,np.int32)
        for j in range(2):
            screen=self._screen(q,j)
            gap=screen[:,2]-self.eps
            why=np.zeros(len(q),np.int32)
            _occlude(*self._human[j],screen,gap,why)
            _occlude(self._screen(v,j),self.tri,self.labels,screen,gap,why)
            if extra is not None:
                _occlude(self._screen(ev,j),et,el,screen,gap,why)
            out[:,j,:2]=screen[:,:2]*self.f+self.c
            out[:,j,2]=self.radius*self.f/screen[:,2]
            uv,rad=out[:,j,:2],out[:,j,2,None]
            why[((uv-rad<0)|(uv+rad>=[self.width,self.height])).any(1)] = 5
            mask[:,j]=why
        return out,mask

    def triangulate(self,uv):
        """Reconstruct from identified pixel pairs alone. No truth or temporal fill."""
        uv=np.array(uv,dtype=float,copy=True)
        if uv.ndim!=3 or uv.shape[1:]!=(2,2):
            raise ValueError('Expected [marker,eye,(u,v)]')
        present=np.isfinite(uv).all(2)
        inside=((uv>=0)&(uv<[self.width,self.height])).all(2)
        why=np.full(len(uv),'ok',dtype='<U18')
        why[~inside.all(1)]='outside'
        why[~present.all(1)]='missing'
        uv[~present|~inside]=np.nan
        disparity=uv[:,0,0]-uv[:,1,0]
        vertical=np.abs(uv[:,0,1]-uv[:,1,1])
        why[(why=='ok')&(vertical>self.tol)]='epipolar'
        why[(why=='ok')&(disparity<=0)]='disparity'
        depth=self.f*self.baseline/np.where(disparity>0,disparity,np.nan)
        why[(why=='ok')&((depth<self.range[0])|(depth>self.range[1]))]='depth'
        ok=why=='ok'
        xyz=np.full((len(uv),3),np.nan)
        xy=(uv[ok].mean(1)-self.c)*depth[ok,None]/self.f
        xyz[ok]=np.column_stack([xy,depth[ok]])@self.R+self.origin
        return dict(uv=uv,xyz=xyz,ok=ok,reason=why,disparity_px=disparity,vertical_px=vertical)

    def _spots(self,v,extra=None,pictures=False,blocked_rays=None):
        """Generate binary coloured discs and measure their raster centroids.

        The local mask gives the same centroid as scanning the full image.
        Reject two markers that overlap in either image rather than guessing.
        """
        raster,blocked=self.visibility(v,extra)
        if blocked_rays is not None:
            robot=np.asarray(blocked_rays,dtype=bool)
            if robot.shape!=blocked.shape:
                raise ValueError('Expected one occlusion flag per marker per camera.')
            blocked[(blocked==0)&robot]=4
        uv=np.full((len(NAMES),2,2),np.nan)
        frames=[]
        for j in range(2):
            if pictures:
                image=np.zeros((self.height,self.width,3),dtype=np.uint8)
                frames.append(image)
            x,y,r=raster[:,j].T
            visible=blocked[:,j]==0
            overlap=(np.hypot(x[:,None]-x,y[:,None]-y)<=(r[:,None]+r+1.))
            np.fill_diagonal(overlap,False)
            blocked[visible&(overlap&visible).any(1),j]=6
            for i in np.flatnonzero(blocked[:,j]==0):
                a=np.arange(int(x[i]-r[i]),int(x[i]+r[i])+1)
                b=np.arange(int(y[i]-r[i]),int(y[i]+r[i])+1)
                yy,xx=np.nonzero((a-x[i])**2+(b[:,None]-y[i])**2<=r[i]**2)
                if len(xx)<8:
                    continue
                uv[i,j]=[a[xx].mean(),b[yy].mean()]
                if pictures:
                    image[b[yy],a[xx]]=COLORS_BGR[i]
        return uv,blocked,frames

    def render(self,v,extra=None,blocked_rays=None):
        """Two synthetic BGR coded-marker masks for testing the detector."""
        return tuple(self._spots(v,extra,pictures=True,blocked_rays=blocked_rays)[2])

    def observe(self,v,extra=None,blocked_rays=None):
        """Synthetic measurements only. Jitter is added to detected centroids."""
        uv,blocked,_=self._spots(v,extra,blocked_rays=blocked_rays)
        if self.sigma_px:
            uv+=self.rng.normal(0.,self.sigma_px,uv.shape)
        packet=self.triangulate(uv)
        packet.update(block=blocked,source='synthetic_markers')
        return packet

    def detect(self,left_bgr,right_bgr):
        """Extract six unique colour codes from two rectified BGR images.

        This basic detector expects saturated circular markers with controlled
        lighting and background. It rejects multiple plausible blobs per code.
        """
        import cv2
        uv=np.full((len(NAMES),2,2),np.nan)
        hues=cv2.cvtColor(COLORS_BGR[None],cv2.COLOR_BGR2HSV)[0,:,0].astype(int)
        for j,image in enumerate((left_bgr,right_bgr)):
            if image.shape!=(self.height,self.width,3) or image.dtype!=np.uint8:
                raise ValueError('Image size or type does not match calibration.')
            hsv=cv2.cvtColor(image,cv2.COLOR_BGR2HSV)
            for k,hue in enumerate(hues):
                h=int(hue)
                mask=cv2.inRange(hsv,(max(0,h-8),155,130),(h+8,255,255))
                if h==0:
                    mask|=cv2.inRange(hsv,(172,155,130),(179,255,255))
                count,_,stats,centres=cv2.connectedComponentsWithStats(mask,8)
                x,y,w,h,area=stats[1:].T
                matches=(area>=8)&(area<=2000)&(w<1.55*h)&(h<1.55*w)&(area>.50*w*h)
                matches&=(x>0)&(y>0)&(x+w<self.width)&(y+h<self.height)
                if matches.sum()==1:
                    uv[k,j]=centres[1:][matches][0]
        packet=self.triangulate(uv)
        packet['source']='image_colour_blobs'
        return packet
