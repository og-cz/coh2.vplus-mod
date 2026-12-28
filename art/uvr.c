#include <math.h>
/* draws a value per corner into the texture sheet; keeps the largest (sg=1) or smallest (sg=-1); 2 px bleed */
void uvr(int n,const float*U,const float*A,int W,int H,float*o,float sg){for(int i=0;i<n;i++){const float*u=U+6*i,*a=A+3*i;float fx=floorf((u[0]+u[2]+u[4])/3),fy=floorf((u[1]+u[3]+u[5])/3);
 float x0=(u[0]-fx)*W,y0=(u[1]-fy)*H,x1=(u[2]-fx)*W,y1=(u[3]-fy)*H,x2=(u[4]-fx)*W,y2=(u[5]-fy)*H,d=(x1-x0)*(y2-y0)-(x2-x0)*(y1-y0);if(fabsf(d)<1e-5f)continue;float L=(fabsf(x1-x0)+fabsf(x2-x0)+fabsf(y1-y0)+fabsf(y2-y0)),e=fminf(.3f,1.5f*L/fabsf(d));
 int xa=(int)fminf(x0,fminf(x1,x2))-2,xb=(int)fmaxf(x0,fmaxf(x1,x2))+2,ya=(int)fminf(y0,fminf(y1,y2))-2,yb=(int)fmaxf(y0,fmaxf(y1,y2))+2;if(xb-xa>2*W||yb-ya>2*H)continue;
 for(int y=ya;y<=yb;y++)for(int x=xa;x<=xb;x++){float b=((x+.5f-x0)*(y2-y0)-(x2-x0)*(y+.5f-y0))/d,c=((x1-x0)*(y+.5f-y0)-(x+.5f-x0)*(y1-y0))/d,k=1-b-c;if(k<-e||b<-e||c<-e)continue;float v=k*a[0]+b*a[1]+c*a[2];float*p=o+((y%H+H)%H)*W+(x%W+W)%W;if((v-*p)*sg>0||*p!=*p)*p=v;}}}
