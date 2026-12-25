/* Same body and self contact, gravity, damping & bending as the original shell.
   Limit extension inside the solver (not at render time). */
#define step baseline_step
#include "../shoulder/fabric_step.c"
#undef step
static float stretch=1.045f,bias=1.15f,omega=1.65f;
static int iterations=80;
static float admissible[MAXC]; 
API void fabric(float *limits,int n){memcpy(admissible,limits,sizeof(float)*n);}
static int list[MAXC];
API void configure(float s, float d, float o, int n){
 stretch=1.f+s;bias=1.f+d;omega=o;iterations=n;
}
static void limit(int*e,float*coeff,int ns,int nd){
 int size=0;
 for(int k=0;k<iterations;k++){
  if(k%36==0||k%360==359||k==iterations-1){
   size=0;
   for(int i=0;i<nd;i++){
    float r=coeff[2*i]*(admissible[i]-.011f);
    if(norm2(sub(y[e[2*i]],y[e[2*i+1]]))>r*r)list[size++]=i;
   }
  }
  float err=0;
  for(int j=0;j<size;j++){
   int i=list[j],a=e[2*i],b=e[2*i+1];
   V d=sub(y[b],y[a]);
   float sq=norm2(d),l=coeff[2*i]*admissible[i];
   if(sq<=l*l)continue;
   float sum=w[a]+w[b];if(sum==0)continue;
   float rel=1-l/sqrtf(sq);
   err=max(err,rel);
   float f=((k%360)<357?omega:1.0f)*rel/sum;
   y[a]=ma(y[a],d,w[a]*f);y[b]=ma(y[b],d,-w[b]*f);
  }
  for(int i=num-1;i>=0;i--)apply(i);
  if(k%36==0&&k>=36&&err<.00025f)break;
  // Recheck actual residual following collision projection. Never change the pin targets.
  if((k+1)%360==0){
   float excess=0;
   for(int i=0;i<nd;i++){
    float q=coeff[i*2]*admissible[i];
    float z=norm2(sub(y[e[i*2]],y[e[i*2+1]]))/(q*q);
    excess=max(excess,z);
   }
   if(excess<1.006f)break;
  }
 }
}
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
  limit(e,coeff,nmid-nf/2,nmid+nf/2);
  for(int i=0;i<nv;i++){if(y[i].z<.005f)y[i].z=.005f;if(y[i].y>-.006f)y[i].y=-.006f;vel[i]=mul(sub(y[i],old[i]),1/delta);}
  if(buffer)memcpy(buffer+s*nv,y,nv*sizeof(V));
  for(int i=0;i<nb;i++){
   Plane p=contact[i];if(p.B>0||dot(p.n,y[p.a])-p.lim>.00015f)continue;
   V a=vel[p.a];float vn=dot(a,p.n);vel[p.a]=ma(mul(a,1-friction),p.n,friction*vn);
  }
 }
 memcpy(out,y,nv*sizeof(V));
}
