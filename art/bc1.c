#include <math.h>
#include <string.h>
typedef unsigned char u8; typedef unsigned short u16;
static u16 q(const float*c){int r=(int)lrintf(fmaxf(0,fminf(255,c[0]))*31/255),g=(int)lrintf(fmaxf(0,fminf(255,c[1]))*63/255),b=(int)lrintf(fmaxf(0,fminf(255,c[2]))*31/255);return r<<11|g<<5|b;}
static void d(u16 c,float*o){o[0]=(c>>11)*255.f/31;o[1]=(c>>5&63)*255.f/63;o[2]=(c&31)*255.f/31;}
void bc1(const u8*im,int w,int h,u8*out){ /* BGR */
 static const float W[4]={1,0,2/3.f,1/3.f};
 for(int by=0;by<h;by+=4)for(int bx=0;bx<w;bx+=4,out+=8){
  float P[16][3],m[3]={0,0,0};
  for(int i=0;i<16;i++){const u8*p=im+3*((by+i/4)*w+bx+i%4);P[i][0]=p[2];P[i][1]=p[1];P[i][2]=p[0];for(int k=0;k<3;k++)m[k]+=P[i][k]/16;}
  float C[3][3]={{0}};for(int i=0;i<16;i++)for(int a=0;a<3;a++)for(int b=0;b<3;b++)C[a][b]+=(P[i][a]-m[a])*(P[i][b]-m[b]);
  float v[3]={1,1,1};for(int t=0;t<8;t++){float n[3],l=1e-9f;for(int a=0;a<3;a++){n[a]=C[a][0]*v[0]+C[a][1]*v[1]+C[a][2]*v[2];l+=n[a]*n[a];}l=sqrtf(l);for(int a=0;a<3;a++)v[a]=n[a]/l;}
  float lo=1e9,hi=-1e9;for(int i=0;i<16;i++){float t=0;for(int k=0;k<3;k++)t+=(P[i][k]-m[k])*v[k];if(t<lo)lo=t;if(t>hi)hi=t;}
  float A[3],B[3];for(int k=0;k<3;k++){A[k]=m[k]+v[k]*hi;B[k]=m[k]+v[k]*lo;}
  float be=1e30;u16 ba=0,bb=0;unsigned bi=0;
  for(int it=0;it<4;it++){u16 a=q(A),b=q(B);if(a<b){u16 t=a;a=b;b=t;}float x[3],y[3],pal[4][3];d(a,x);d(b,y);for(int j=0;j<4;j++)for(int k=0;k<3;k++)pal[j][k]=x[k]*W[j]+y[k]*(1-W[j]);
   unsigned ix=0;float e=0,aa=0,bb2=0,ab=0,ax[3]={0},bx2[3]={0};
   for(int i=0;i<16;i++){int bj=0;float bd=1e30;for(int j=0;j<(a==b?1:4);j++){float s=0;for(int k=0;k<3;k++){float t=P[i][k]-pal[j][k];s+=t*t;}if(s<bd){bd=s;bj=j;}}e+=bd;ix|=(unsigned)bj<<(2*i);float w1=W[bj],w0=1-w1;aa+=w1*w1;bb2+=w0*w0;ab+=w1*w0;for(int k=0;k<3;k++){ax[k]+=w1*P[i][k];bx2[k]+=w0*P[i][k];}}
   if(e<be){be=e;ba=a;bb=b;bi=ix;} float D=aa*bb2-ab*ab;if(D<1e-4f)break;for(int k=0;k<3;k++){A[k]=(ax[k]*bb2-bx2[k]*ab)/D;B[k]=(bx2[k]*aa-ax[k]*ab)/D;}}
  out[0]=ba;out[1]=ba>>8;out[2]=bb;out[3]=bb>>8;memcpy(out+4,&bi,4);
 }}
