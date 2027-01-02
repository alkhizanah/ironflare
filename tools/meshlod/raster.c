#include <math.h>
#include <stdint.h>
#include <stdlib.h>
typedef struct{float x,y,z,w;} V;
void draw(const float*P,const float*N,const float*U,const float*C,const uint32_t*I,int nt,const uint8_t*T,int tw,int th,const float*M,int W,int H,int cull,float cut,float*Z,uint8_t*O,const float*L){
 for(int t=0;t<nt;t++){ const uint32_t*i=I+t*3; V v[3]; int bad=0;
  for(int k=0;k<3;k++){ const float*p=P+i[k]*3; float q[4]; for(int r=0;r<4;r++) q[r]=M[r*4]*p[0]+M[r*4+1]*p[1]+M[r*4+2]*p[2]+M[r*4+3]; if(q[3]<0.02f){bad=1;break;} v[k].w=1/q[3]; v[k].x=(q[0]*v[k].w*.5f+.5f)*W; v[k].y=(.5f-q[1]*v[k].w*.5f)*H; v[k].z=q[2]; }
  if(bad) continue;
  float A=(v[1].x-v[0].x)*(v[2].y-v[0].y)-(v[2].x-v[0].x)*(v[1].y-v[0].y);
  if(fabsf(A)<1e-9f) continue; if(cull&&A>0) continue;
  float a=fminf(v[0].x,fminf(v[1].x,v[2].x)),b=fmaxf(v[0].x,fmaxf(v[1].x,v[2].x)),c=fminf(v[0].y,fminf(v[1].y,v[2].y)),d=fmaxf(v[0].y,fmaxf(v[1].y,v[2].y));
  int x0=a<0?0:(int)a,x1=b>=W?W-1:(int)b,y0=c<0?0:(int)c,y1=d>=H?H-1:(int)d;
  for(int y=y0;y<=y1;y++)for(int x=x0;x<=x1;x++){ float px=x+.5f,py=y+.5f;
   float w0=((v[1].x-px)*(v[2].y-py)-(v[2].x-px)*(v[1].y-py))/A,w1=((v[2].x-px)*(v[0].y-py)-(v[0].x-px)*(v[2].y-py))/A,w2=1-w0-w1;
   if(w0<0||w1<0||w2<0) continue;
   float q=w0*v[0].w+w1*v[1].w+w2*v[2].w,z=1/q; int at=y*W+x; if(z>=Z[at]) continue;
   float b0=w0*v[0].w*z,b1=w1*v[1].w*z,b2=w2*v[2].w*z; float col[3]={1,1,1};
   if(T){ float u=b0*U[i[0]*2]+b1*U[i[1]*2]+b2*U[i[2]*2],s=b0*U[i[0]*2+1]+b1*U[i[1]*2+1]+b2*U[i[2]*2+1]; u-=floorf(u); s-=floorf(s); int tx=u*tw,ty=s*th; if(tx>=tw)tx=tw-1; if(ty>=th)ty=th-1; const uint8_t*g=T+(ty*tw+tx)*4; if(cut>0&&g[3]<cut*255) continue; for(int k=0;k<3;k++) col[k]=g[k]/255.f; }
   float n[3]; for(int k=0;k<3;k++){ n[k]=b0*N[i[0]*3+k]+b1*N[i[1]*3+k]+b2*N[i[2]*3+k]; col[k]*=b0*C[i[0]*4+k]+b1*C[i[1]*4+k]+b2*C[i[2]*4+k]; }
   float l=sqrtf(n[0]*n[0]+n[1]*n[1]+n[2]*n[2])+1e-9f,e=(n[0]*L[0]+n[1]*L[1]+n[2]*L[2])/l; float s=L[0]==0&&L[1]==0?1.f:.55f+.15f*n[1]/l+.75f*(e>0?e:0); Z[at]=z; for(int k=0;k<3;k++){ float f=powf(col[k],1.f)*s*255; O[at*3+k]=f>255?255:f; }
  } } }
