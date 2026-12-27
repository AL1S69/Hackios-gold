/* 1080 x 2400, opaque output. Only repaint changing tiles on the uncached LK scanout. */
struct art {unsigned short w,h;const unsigned char *p;};
#include "art.h"
#define INK 0xff090f1bU
#define ICE 0xffeef5ffU
#define MINT 0xff77efd3U
#define DIM 0xff9aaec8U
static unsigned mix48(unsigned a,unsigned b,int t){
 unsigned c=0xff000000;
 for(int i=0;i<24;i+=8)c|=((((a>>i)&255)*(255-t)+((b>>i)&255)*t+127)/255)<<i;
 return c;
}
static void art48(int x,int y,const struct art *a,unsigned fg,unsigned bg){
 const unsigned char *p=a->p;int n=0;unsigned c=0;
 for(int j=0;j<a->h;j++)for(int i=0;i<a->w;i++){
  if(!n){unsigned v=*p++;n=(v&15)+1;if(n==16)n+=*p++;c=mix48(bg,fg,(v>>4)*17);}
  n--;if(c!=bg)fb_px(x+i,y+j,c);
 }
}
static void round48(int x,int y,int w,int h,int r,unsigned c){
 for(int i=0;i<h;i++){
  int d=i<r?r-1-i:i>=h-r?i-(h-r):0,k=0;
  while((r-k)*(r-k)+d*d>r*r)k++;
  fb_rect(x+k,y+i,w-2*k,1,c);
 }
}
static void card48(int i,int selected){
 int y=826+i*253;unsigned bg=selected?MINT:0xff141f31,fg=selected?0xff082c32:ICE;
 unsigned badge=selected?0xff56d8bd:0xff213148;
 round48(66,y,948,222,43,selected?0xffacffea:0xff26354a);round48(68,y+2,944,218,41,bg);
 round48(112,y+45,132,132,36,badge);art48(134,y+67,icons[i],selected?fg:MINT,badge);
 art48(290,y+81-titles[i]->h/2,titles[i],fg,bg);art48(292,y+149-subs[i]->h/2,subs[i],selected?0xff195550:DIM,bg);
 for(int j=-22;j<=22;j++)fb_rect(937-(j<0?-j:j),y+110+j,8,1,selected?fg:0xff57708e);
}
static void base48(int sel){
 fb_rect(0,0,1080,2400,INK);
 /* Northern lights: layered contours, no bitmap or floating point. */
 for(int j=0;j<44;j++)for(int x=0;x<1080;x++){
  int q=x-520,u=q*q/1024;
  int y=574+(q*(u-158))/560+j*2+(j*(x-540)*(x-540))/130000;
  unsigned c=mix48(0xff2853a5,MINT,x*255/1080);
  fb_rect(x,y,1,2,mix48(INK,c,212-j*4));
 }
 round48(72,140,16,16,8,MINT);art48(108,138,&brand,ICE,INK);art48(1006-note.w,139,&note,DIM,INK);
 art48(76,403,&zone,DIM,INK);art48(1003-bat.w,403,&bat,DIM,INK);
 art48(72,703,&head,ICE,INK);art48(1004-num.w,736,&num,DIM,INK);
 for(int i=0;i<4;i++)card48(i,sel==i);
 fb_rect(76,2110,928,2,0xff26354a);
 art48(209,2202,&vol,ICE,INK);art48(704,2202,&power,ICE,INK);
 for(int i=0;i<15;i++){fb_rect(121-i,2194+i,2*i+1,1,MINT);fb_rect(121-i,2241-i,2*i+1,1,MINT);}
 round48(617,2196,43,43,21,MINT);round48(622,2201,33,33,16,INK);round48(635,2187,7,31,3,MINT);
}
static void clock48(int seconds,int temp){
 fb_rect(65,234,530,143,INK);fb_rect(770,284,246,90,INK);
 int x=68;
 for(int i=0;i<3;i++){
  int v=(seconds<0?0:seconds)/(i==0?3600:i==1?60:1)%60;
  for(int k=0;k<2;k++){art48(x,240,big[seconds<0?11:k?v%10:v/10],ICE,INK);x+=69;}
  if(i<2){art48(x-18,240,big[10],MINT,INK);x+=35;}
 }
 int t=temp<0?-temp:temp;
 if(temp<0)art48(832,304,sm[11],MINT,INK);
 art48(858,304,sm[temp==999?11:t/10],MINT,INK);art48(884,304,sm[temp==999?11:t%10],MINT,INK);art48(923,308,&deg,MINT,INK);
}
static void timer48(int left){
 int x=(1080-autoa.w-69)/2;
 fb_rect(70,1880,940,140,INK);art48(x,1896,sm[left/10],MINT,INK);art48(x+26,1896,sm[left%10],MINT,INK);art48(x+69,1900,&autoa,ICE,INK);
 round48(76,1982,928,12,6,0xff26364e);round48(76,1982,928*left/60,12,6,MINT);
}
static void go48(int i){
 fb_rect(0,1860,1080,185,INK);art48((1080-go.w)/2,1910,&go,MINT,INK);
 if(i<0){fb_rect(0,1860,1080,185,INK);art48((1080-fail.w)/2,1910,&fail,ICE,INK);}
}
