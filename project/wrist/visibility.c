/* Visibility of point-like markers in one pinhole view. No image detection
   or triangulation is performed here. Every layer is tested on both faces. */
#include <stdint.h>
#include <math.h>
#ifdef _WIN32
#define API __declspec(dllexport)
#else
#define API
#endif

/* Inputs: vertex and target coordinates in camera space as (x/z, y/z, z).
   All vertices of a tested layer must have positive z. nearest[] is initialized
   to the target depth minus the endpoint tolerance by the caller. */
API void cast_centres(const double *restrict v, const int32_t *restrict tri,
                      const int32_t *restrict classes, int nt,
                      const double *restrict q, int nq,
                      double *restrict nearest, int32_t *restrict block) {
    for (int i=0;i<nt;i++) {
        const double *a=v+3*tri[3*i], *b=v+3*tri[3*i+1], *c=v+3*tri[3*i+2];
        double lo=fmin(a[0],fmin(b[0],c[0])), hi=fmax(a[0],fmax(b[0],c[0]));
        double bottom=fmin(a[1],fmin(b[1],c[1])), top=fmax(a[1],fmax(b[1],c[1]));
        double dz=fmin(a[2],fmin(b[2],c[2]));
        for (int j=0;j<nq;j++) {
            double x=q[3*j], y=q[3*j+1];
            if(x<lo || x>hi || y<bottom || y>top || dz>=nearest[j])continue;
            double u=b[0]-a[0], w=b[1]-a[1], r=c[0]-a[0], s=c[1]-a[1];
            double d=u*s-w*r;
            if(fabs(d)<1.e-18)continue;
            x-=a[0]; y-=a[1];
            double f=(x*s-y*r)/d, g=(u*y-w*x)/d;
            if(f<0. || g<0. || f+g>1.)continue;
            double depth=1./((1.-f-g)/a[2]+f/b[2]+g/c[2]);
            if(depth<nearest[j]) {nearest[j]=depth; block[j]=classes[i];}
        }
    }
}
