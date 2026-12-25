/* Position based elastic shell experiment, metres. Human distance field and non-adjacent cloth contacts. */
#include <math.h>
#include <stdlib.h>
#include <stdio.h>
#include <stdint.h>
#include <string.h>
#define API __declspec(dllexport)
typedef struct {float x,y,z;} V;
static inline V add(V x,V y){return (V){x.x+y.x,x.y+y.y,x.z+y.z};}
static inline V sub(V x,V y){return (V){x.x-y.x,x.y-y.y,x.z-y.z};}
static inline V mul(V x,float d){return (V){x.x*d,x.y*d,x.z*d};}
static inline V ma(V x,V y,float d){return (V){x.x+y.x*d,x.y+y.y*d,x.z+y.z*d};}
static inline float dot(V x,V y){return x.x*y.x+x.y*y.y+x.z*y.z;}
static inline V cross(V x,V y){return (V){x.y*y.z-x.z*y.y,x.z*y.x-x.x*y.z,x.x*y.y-x.y*y.x};}
static inline float norm2(V a){return dot(a,a);}
static inline float max(float a,float b){return a>b?a:b;}
static inline float min(float a,float b){return a<b?a:b;}
static inline float clip(float f){return max(0,min(1,f));}
static inline V lo(V a,V b){return (V){min(a.x,b.x),min(a.y,b.y),min(a.z,b.z)};}
static inline V hi(V a,V b){return (V){max(a.x,b.x),max(a.y,b.y),max(a.z,b.z)};}
/* Closest point barycentric coordinates for a triangle. */
static inline V bary(V p,V a,V b,V c){
 V ab=sub(b,a),ac=sub(c,a),ap=sub(p,a),bp=sub(p,b),cp=sub(p,c);
 float i=dot(ab,ap),j=dot(ac,ap);
 if(i<=0 && j<=0)return (V){1,0,0};
 float k=dot(ab,bp),l=dot(ac,bp);
 if(k>=0 && l<=k)return (V){0,1,0};
 float r=i*l-k*j;
 if(r<=0&&i>=0&&k<=0){float s=i/(i-k+1e-18f);return (V){1-s,s,0};}
 float u=dot(ab,cp),v=dot(ac,cp);
 if(v>=0&&u<=v)return (V){0,0,1};
 float t=u*j-i*v;
 if(t<=0&&j>=0&&v<=0){float s=j/(j-v+1e-18f);return (V){1-s,0,s};}
 float z=k*v-u*l;
 if(z<=0&&l>=k&&u>=v){float s=(l-k)/((l-k)+(u-v)+1e-18f);return (V){0,1-s,s};}
 float w=1/(z+t+r+1e-22f);return (V){z*w,t*w,r*w};
}
static inline V blend(V a,V b,V c,V w){return ma(ma(mul(a,w.x),b,w.y),c,w.z);}
#define NX 210
#define NY 166
#define NZ 453
#define DS .004f
#define DIM (NX*NY*NZ)
const V org={-.420f,-.939f,-.020f};
static float field[DIM];
static inline int ind(int x,int y,int z){return x+NX*(y+NY*z);}
static inline V tocell(V p){return mul(sub(p,org),1/DS);}
API void sdf(V* v,int* f,int nf){
 const float R=.021f;V pad={R,R,R};
 for(int i=0;i<DIM;i++)field[i]=R*R;
 for(int i=0;i<nf;i++){
  V a=v[f[i*3]],b=v[f[i*3+1]],c=v[f[i*3+2]],n=cross(sub(b,a),sub(c,a));
  if(norm2(n)<1e-22f)continue;
  V lower=tocell(sub(lo(lo(a,b),c),pad)),upper=tocell(add(hi(hi(a,b),c),pad));
  int x0=max(0,lower.x),y0=max(0,lower.y),z0=max(0,lower.z);
  int x1=min(NX-1,upper.x),y1=min(NY-1,upper.y),z1=min(NZ-1,upper.z);
  for(int z=z0;z<=z1;z++)for(int y=y0;y<=y1;y++)for(int x=x0;x<=x1;x++){
   V p=ma(org,(V){x,y,z},DS);
   float* d=&field[ind(x,y,z)];
   V m=bary(p,a,b,c),diff=sub(p,blend(a,b,c,m));
   float d2=norm2(diff);
   if(d2<fabsf(*d))*d=dot(diff,n)<0?-d2:d2;
  }
 }
 for(int i=0;i<DIM;i++)field[i]=sqrtf(fabsf(field[i]));
}
// Conservative hand surface for the stationary half-fist. Only fill crevices between fingers.
API void hull(V* dirs,float* bounds,int n,V*hands,int nh){
 V low=hands[0],high=hands[0];
 for(int k=1;k<nh;k++){low=lo(low,hands[k]);high=hi(high,hands[k]);}
 V pad={.021f,.021f,.021f};
 low=tocell(sub(low,pad));high=tocell(add(high,pad));
 for(int k=low.z;k<=high.z;k++)for(int j=low.y;j<=high.y;j++)for(int i=low.x;i<=high.x;i++){
    V p=ma(org,(V){i,j,k},DS);
    float r=-1;
    for(int l=0;l<n;l++)r=max(r,dot(dirs[l],p)-bounds[l]);
    int id=ind(i,j,k);field[id]=min(field[id],r);
 }
}
static inline float lerp(float a,float b,float u){return a+u*(b-a);}
static inline float lookup(V p,V*grad){
 V q=tocell(p);int i=q.x,j=q.y,k=q.z;
 if(i<0||j<0||k<0||i>=NX-1||j>=NY-1||k>=NZ-1)return .05f;
 const float *a=field+ind(i,j,k),*b=a+NX*NY;
 if(*a>.019f)return *a;
 float x=q.x-i,y=q.y-j,z=q.z-k;
 float l00=lerp(a[0],b[0],z),l01=lerp(a[1],b[1],z),l10=lerp(a[NX],b[NX],z),l11=lerp(a[NX+1],b[NX+1],z);
 float l0=lerp(l00,l01,x),l1=lerp(l10,l11,x);
 float gx=lerp(l01-l00,l11-l10,y),gy=l1-l0,gz=lerp(lerp(b[0]-a[0],b[1]-a[1],x),lerp(b[NX]-a[NX],b[NX+1]-a[NX+1],x),y);
 *grad=(V){gx,gy,gz};return lerp(l0,l1,y);
}
#define MAXV 9000
#define MAXC 130000
static V y[MAXV],old[MAXV],vel[MAXV];
static float w[MAXV];
typedef struct {int a,b,c,d;float A,B,C,D;V n;float lim;} Plane;
static Plane contact[MAXC];
static int num=0,nb=0;
static float wall=.0042f,thick=.0032f,skin=.0035f;
static void bodyplane(int a,int b,float x){
 V p=ma(mul(y[a],1-x),y[b],x),n={0};
 float r=lookup(p,&n),len=norm2(n);
 if(r>=wall+skin||len<1e-10f||num>=MAXC)return;
 n=mul(n,1/sqrtf(len));
 float A=1-x,B=x,den=A*A*w[a]+B*B*w[b];
 if(den==0)return;
 contact[num++]=(Plane){a,b,0,0,A,B,0,0,n,dot(n,p)+(wall-r)};
}
#define HASHMASK 65535
static int head[HASHMASK+1],next[MAXV];
static inline int hash(int x,int y,int z){return ((uint32_t)x*73856093u^(uint32_t)y*19349663u^(uint32_t)z*83492791u)&HASHMASK;}
static inline V cell(V p){return ma((V){100,100,100},p,50.f);}
/* Interior edge contacts: sort into cells by segment AABB. Evaluate each pair once. */
#define NSLOTS 430000
static int eid[NSLOTS],nextedge[NSLOTS],headedge[HASHMASK+1],checks[30000];
static V emn[30000],emx[30000]; 
static inline void edgepair(int a,int b,int c,int d,float r2){
 if(a==c||a==d||b==c||b==d)return;
 V u=sub(y[b],y[a]),v=sub(y[d],y[c]),t=sub(y[c],y[a]);
 float aa=dot(u,u),ab=dot(u,v),bb=dot(v,v),det=aa*bb-ab*ab;
 if(det<1e-16f)return;
 float at=dot(u,t),bt=dot(v,t),s1=(bb*at-ab*bt),s2=(ab*at-aa*bt);
 if(s1<=0||s2<=0||s1>=det||s2>=det)return;
 float l=s1/det,r=s2/det;
 V n=ma(ma(t,u,-l),v,r);float ds=norm2(n);
 if(ds<r2&&ds>1e-17f&&num<MAXC)contact[num++]=(Plane){a,b,c,d,l-1,-l,1-r,r,mul(n,1/sqrtf(ds)),thick};
}
static void edgeplanes(int*e,int ne){
 float R=(thick+skin)*.5f;
 V pad={R,R,R};int idx=0;memset(headedge,-1,sizeof(headedge));memset(checks,-1,ne*sizeof(int));
 for(int i=0;i<ne;i++){
  int a=e[2*i],b=e[2*i+1];V l=emn[i]=sub(lo(y[a],y[b]),pad),h=emx[i]=add(hi(y[a],y[b]),pad),lc=cell(l),hc=cell(h);
  int hx=hc.x,hy=hc.y,hz=hc.z;
  for(int x=lc.x;x<=hx;x++)for(int yy=lc.y;yy<=hy;yy++)for(int z=lc.z;z<=hz;z++){
   int k=hash(x,yy,z);
   for(int id=headedge[k];id>=0;id=nextedge[id]){
    int j=eid[id];if(checks[j]==i||i==j)continue;checks[j]=i;
    V L=emn[j],H=emx[j];
    if(l.x>H.x||l.y>H.y||l.z>H.z||h.x<L.x||h.y<L.y||h.z<L.z)continue;
    edgepair(a,b,e[j*2],e[j*2+1],4*R*R);
   }
   if(idx>=NSLOTS)return;
   eid[idx]=i;nextedge[idx]=headedge[k];headedge[k]=idx++;
  }
 }
}
static void planes(int nv,int*faces,int nf,int*edges,int ne){
 num=0;memset(head,-1,sizeof(head));
 for(int i=0;i<nv;i++){
  bodyplane(i,i,0);
  V p=cell(y[i]);int h=hash(p.x,p.y,p.z);next[i]=head[h];head[h]=i;
 }
 for(int i=0;i<ne;i++)bodyplane(edges[2*i],edges[2*i+1],.5f);
 nb=num;
 edgeplanes(edges,ne);
 float R=thick+skin,R2=R*R;
 V pad={R,R,R};
 for(int i=0;i<nf;i++){
  int a=faces[i*3],b=faces[i*3+1],c=faces[i*3+2];
  V A=y[a],B=y[b],C=y[c],low=sub(lo(lo(A,B),C),pad),high=add(hi(hi(A,B),C),pad);
  V d=cell(low),e=cell(high);
  int x1=e.x,y1=e.y,z1=e.z;
  for(int ix=d.x;ix<=x1;ix++)for(int iy=d.y;iy<=y1;iy++)for(int iz=d.z;iz<=z1;iz++){
   for(int j=head[hash(ix,iy,iz)];j!=-1;j=next[j]){
    if(j==a||j==b||j==c)continue;
    V p=y[j];if(p.x<low.x||p.x>high.x||p.y<low.y||p.y>high.y||p.z<low.z||p.z>high.z)continue;
    V u=bary(p,A,B,C),n=sub(p,blend(A,B,C,u));float ds=norm2(n);
    if(ds<R2&&ds>1e-16f&&num<MAXC)
      contact[num++]=(Plane){j,a,b,c,1,-u.x,-u.y,-u.z,mul(n,1/sqrtf(ds)),thick};
   }
  }
 }
}
static inline void apply(int i){
 Plane p=contact[i];
 V r=ma(mul(y[p.a],p.A),y[p.b],p.B);
 if(i>=nb)r=ma(ma(r,y[p.c],p.C),y[p.d],p.D);
 float gap=p.lim-dot(r,p.n);if(gap<=0)return;
 float den=w[p.a]*p.A*p.A+w[p.b]*p.B*p.B+w[p.c]*p.C*p.C+w[p.d]*p.D*p.D;
 if(den<1e-6f)return;
 V dp=mul(p.n,gap/den);
 y[p.a]=ma(y[p.a],dp,w[p.a]*p.A);y[p.b]=ma(y[p.b],dp,w[p.b]*p.B);
 if(i>=nb){y[p.c]=ma(y[p.c],dp,w[p.c]*p.C);y[p.d]=ma(y[p.d],dp,w[p.d]*p.D);}
}
static inline void relax(int *e,float *coeff,int i){
 int a=e[2*i],b=e[2*i+1];V d=sub(y[b],y[a]);
 float len=sqrtf(norm2(d)+1e-19f),sum=w[a]+w[b];if(sum==0)return;
 float val=(1-coeff[i*2]/len)*coeff[i*2+1]/sum;
 y[a]=ma(y[a],d,val*w[a]);y[b]=ma(y[b],d,-val*w[b]);
}
API void init(V*rest,int nv,int*grip,int ng,float margin,float width,float search){
 for(int i=0;i<nv;i++){w[i]=1;y[i]=rest[i];vel[i]=(V){0};}
 for(int i=0;i<ng;i++)w[grip[i]]=0;
 wall=margin;thick=width;skin=search;
}
static V *buffer=0;
API void capture(V*dst){buffer=dst;}
API void step(V*out,int nv,int*tri,int nf,int*e,int ne,int nmid,float*coeff,int*grip,int ng,V*targets,int steps,int it,float delta,float damping,float friction,float gravity){
 V first[60];for(int i=0;i<ng;i++)first[i]=y[grip[i]];
 for(int s=0;s<steps;s++){
  planes(nv,tri,nf,e,nmid);
  for(int i=0;i<nv;i++){old[i]=y[i];y[i]=ma(y[i],vel[i],delta*damping);y[i].z-=gravity*delta*delta;}
  for(int i=0;i<ng;i++)y[grip[i]]=ma(first[i],sub(targets[i],first[i]),(s+1.f)/steps);
  for(int j=0;j<it;j++){
   if(j&1)for(int i=ne-1;i>=0;i--)relax(e,coeff,i);
   else for(int i=0;i<ne;i++)relax(e,coeff,i);
   for(int i=num-1;i>=0;i--)apply(i);
  }
  for(int i=0;i<nv;i++){if(y[i].z<.005f)y[i].z=.005f;if(y[i].y>-.006f)y[i].y=-.006f;vel[i]=mul(sub(y[i],old[i]),1/delta);}
  if(buffer)memcpy(buffer+s*nv,y,nv*sizeof(V));
  for(int i=0;i<nb;i++){
   Plane p=contact[i];if(p.B>0||dot(p.n,y[p.a])-p.lim>.00015f)continue;
   V a=vel[p.a];float vn=dot(a,p.n);vel[p.a]=ma(mul(a,1-friction),p.n,friction*vn);
  }
 }
 memcpy(out,y,nv*sizeof(V));
}
