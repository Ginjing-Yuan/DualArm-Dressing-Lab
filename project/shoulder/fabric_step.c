// Shared solver, plus continuation of a forward simulation and a distance query.
#include "../roundtrip/kernel.c"
API void resume_state(int n, V *p, V *v){memcpy(y,p,n*sizeof(V));memcpy(vel,v,n*sizeof(V));}
API void velocity(int n, V *v){memcpy(v,vel,n*sizeof(V));}
API void query(int n, V *p,float *a){for(int i=0;i<n;i++){V normal={0};a[i]=lookup(p[i],&normal);}}
