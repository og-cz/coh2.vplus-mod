#include <math.h>
typedef unsigned char u8;
/* tris: xyz(3*3) in screen space (x,y pix, z depth, bigger = nearer), uv(3*2), shade per tri; tex BGRA */
void ras(int n,const float*P,const float*U,const float*S,const u8*tex,int tw,int th,int W,int H,float*Z,u8*img){
 for(int i=0;i<n;i++){const float*p=P+9*i,*u=U+6*i;float x0=p[0],y0=p[1],x1=p[3],y1=p[4],x2=p[6],y2=p[7];float a=(x1-x0)*(y2-y0)-(x2-x0)*(y1-y0);if(fabsf(a)<1e-6f)continue;
  int xa=(int)floorf(fminf(x0,fminf(x1,x2))),xb=(int)ceilf(fmaxf(x0,fmaxf(x1,x2))),ya=(int)floorf(fminf(y0,fminf(y1,y2))),yb=(int)ceilf(fmaxf(y0,fmaxf(y1,y2)));if(xa<0)xa=0;if(ya<0)ya=0;if(xb>=W)xb=W-1;if(yb>=H)yb=H-1;
  for(int y=ya;y<=yb;y++)for(int x=xa;x<=xb;x++){float w1=((x-x0)*(y2-y0)-(x2-x0)*(y-y0))/a,w2=((x1-x0)*(y-y0)-(x-x0)*(y1-y0))/a,w0=1-w1-w2;if(w0<0||w1<0||w2<0)continue;float z=w0*p[2]+w1*p[5]+w2*p[8];if(z<=Z[y*W+x])continue;
   float s=w0*u[0]+w1*u[2]+w2*u[4],t=w0*u[1]+w1*u[3]+w2*u[5];s-=floorf(s);t-=floorf(t);const u8*c=tex+4*(((int)(t*th)%th)*tw+(int)(s*tw)%tw);if(c[3]<128)continue;Z[y*W+x]=z;for(int k=0;k<3;k++){float v=c[k]*S[i];img[3*(y*W+x)+k]=v>255?255:v;}}}}
