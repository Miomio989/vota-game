/* MBSE G-buffer rasterizer: writes triangle id + barycentrics + depth (larger z = nearer). */
#include <math.h>
void raster(int W,int H,int nt,const float*v,int*id,float*zb,float*bary,int clear){
  if(clear){ for(int i=0;i<W*H;i++){id[i]=-1;zb[i]=-1e30f;} }
  for(int t=0;t<nt;t++){
    const float*p=v+t*9;
    float x0=p[0],y0=p[1],z0=p[2],x1=p[3],y1=p[4],z1=p[5],x2=p[6],y2=p[7],z2=p[8];
    float area=(x1-x0)*(y2-y0)-(x2-x0)*(y1-y0);
    if(fabsf(area)<1e-9f) continue;
    float inv=1.0f/area;
    int minx=(int)floorf(fminf(x0,fminf(x1,x2))-0.5f), maxx=(int)ceilf(fmaxf(x0,fmaxf(x1,x2))+0.5f);
    int miny=(int)floorf(fminf(y0,fminf(y1,y2))-0.5f), maxy=(int)ceilf(fmaxf(y0,fmaxf(y1,y2))+0.5f);
    if(minx<0)minx=0; if(miny<0)miny=0; if(maxx>W-1)maxx=W-1; if(maxy>H-1)maxy=H-1;
    for(int y=miny;y<=maxy;y++){
      float py=y+0.5f;
      for(int x=minx;x<=maxx;x++){
        float px=x+0.5f;
        float w0=((x1-px)*(y2-py)-(x2-px)*(y1-py))*inv;
        float w1=((x2-px)*(y0-py)-(x0-px)*(y2-py))*inv;
        float w2=1.0f-w0-w1;
        if(w0<-1e-4f||w1<-1e-4f||w2<-1e-4f) continue;
        float z=w0*z0+w1*z1+w2*z2;
        int k=y*W+x;
        if(z>zb[k]){zb[k]=z;id[k]=t;bary[k*2]=w1;bary[k*2+1]=w2;}
      }
    }
  }
}
