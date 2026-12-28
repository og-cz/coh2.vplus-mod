#include <math.h>
#include <stdlib.h>
typedef unsigned char u8;
/* smooth normals + normal map + soft sky/sun light. P screen xyz, NN view normals per vertex, TT,BB per tri view tangents, tex BGR+shine, nm: nx,ny int8 pairs */
void ras2(int n,const float*P,const float*U,const float*NN,const float*TT,const float*BB,const u8*tex,const float*nm,int tw,int th,int W,int H,float*Z,float*img,const float*L,float gain,float bump){
 float hx=L[0],hy=L[1],hz=L[2]+1,hl=1/sqrtf(hx*hx+hy*hy+hz*hz);hx*=hl;hy*=hl;hz*=hl;
 for(int i=0;i<n;i++){const float*p=P+9*i,*u=U+6*i,*nn=NN+9*i,*T=TT+3*i,*B=BB+3*i;float x0=p[0],y0=p[1],x1=p[3],y1=p[4],x2=p[6],y2=p[7];float a=(x1-x0)*(y2-y0)-(x2-x0)*(y1-y0);if(fabsf(a)<1e-6f)continue;
  int xa=(int)floorf(fminf(x0,fminf(x1,x2))),xb=(int)ceilf(fmaxf(x0,fmaxf(x1,x2))),ya=(int)floorf(fminf(y0,fminf(y1,y2))),yb=(int)ceilf(fmaxf(y0,fmaxf(y1,y2)));if(xa<0)xa=0;if(ya<0)ya=0;if(xb>=W)xb=W-1;if(yb>=H)yb=H-1;
  float ua=fabsf((u[2]-u[0])*(u[5]-u[1])-(u[4]-u[0])*(u[3]-u[1]))*tw*th;int r=(int)(sqrtf(ua/fabsf(a))*.5f);if(r>4)r=4;
  for(int y=ya;y<=yb;y++)for(int x=xa;x<=xb;x++){float w1=((x-x0)*(y2-y0)-(x2-x0)*(y-y0))/a,w2=((x1-x0)*(y-y0)-(x-x0)*(y1-y0))/a,w0=1-w1-w2;if(w0<0||w1<0||w2<0)continue;float z=w0*p[2]+w1*p[5]+w2*p[8];if(z<=Z[y*W+x])continue;
   float s=w0*u[0]+w1*u[2]+w2*u[4],t=w0*u[1]+w1*u[3]+w2*u[5];s-=floorf(s);t-=floorf(t);int sx=(int)(s*tw),sy=(int)(t*th);float c[4]={0},ax=0,ay=0;int k=0;
   for(int dy=-r;dy<=r;dy++)for(int dx=-r;dx<=r;dx++){int o=((sy+dy+th)%th)*tw+(sx+dx+tw)%tw;for(int q=0;q<4;q++)c[q]+=tex[4*o+q];if(nm){ax+=nm[2*o];ay+=nm[2*o+1];}k++;}
   for(int q=0;q<4;q++)c[q]/=k;ax*=bump/k;ay*=bump/k;
   float X=w0*nn[0]+w1*nn[3]+w2*nn[6]+ax*T[0]+ay*B[0],Y=w0*nn[1]+w1*nn[4]+w2*nn[7]+ax*T[1]+ay*B[1],K=w0*nn[2]+w1*nn[5]+w2*nn[8]+ax*T[2]+ay*B[2];float l=1/(sqrtf(X*X+Y*Y+K*K)+1e-6f);X*=l;Y*=l;K*=l;
   float d=X*L[0]+Y*L[1]+K*L[2];if(d<0)d=0;float h=X*hx+Y*hy+K*hz;if(h<0)h=0;float sky=.5f+.5f*Y;float sh=gain*(.26f+.26f*sky+.72f*d),sp=c[3]/255.f*powf(h,18)*150.f;Z[y*W+x]=z;for(int q=0;q<3;q++)img[3*(y*W+x)+q]=c[q]*sh+sp;}}}
