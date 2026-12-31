#include <stdint.h>
#include <stdio.h>
#include <assert.h>
#include "logic.h"
static unsigned pixels[2400][1080];
static void fb_px(int x,int y,unsigned c){assert(x>=0&&x<1080&&y>=0&&y<2400);pixels[y][x]=c;}
static void fb_rect(int x,int y,int w,int h,unsigned c){for(int j=0;j<h;j++)for(int i=0;i<w;i++)fb_px(x+i,y+j,c);}
#include "ui.h"
static int press(struct menu48 *m,int key,unsigned time){int r=-1;for(int j=0;j<5;j++)r=step48(m,key,time,1000);return r;}
int main(void){
 for(int i=0;i<4;i++){
  assert(quiet53(i)==(i!=3));
  struct menu48 m={0};assert(press(&m,4,100)==-1);
  for(int j=0;j<i;j++){press(&m,0,110+j*30);press(&m,2,120+j*30);press(&m,2,130+j*30);assert(m.sel==j+1);}
  press(&m,0,210);assert(press(&m,4,220)==i);
  assert(step48(&m,0,60219,1000)==-1);assert(step48(&m,0,60220,1000)==0);
 }
 struct menu48 m={0};press(&m,0,100);press(&m,1,40000);assert(m.sel==3);press(&m,6,45100);assert(press(&m,4,50000)==-1);assert(step48(&m,4,100000,1000)==0);
 assert(mode48(0xabcdeff8,1)==0xabcdeff2&&mode48(0x12341234,2)==0x12341233);
 assert(shanghai48(16,0,0)==0&&shanghai48(23,59,59)==28799&&shanghai48(24,0,0)==-1);
 assert(ntc48(750)==25 && ntc48(0)==999 && ntc48(4095)==999);
 base48(0);for(int i=0;i<4;i++){card48(i,1);card48(i,0);}card48(0,1);clock48(-1,999);clock48(0,-30);for(int i=1;i<=60;i++)timer48(i);
 clock48(12*3600+34*60+56,28);assert(fwrite(pixels,1,sizeof pixels,stdout)==sizeof pixels);dismiss51();for(int y=0;y<2400;y++)for(int x=0;x<1080;x++)assert(pixels[y][x]==0xff000000u);fprintf(stderr,"PASS iOS-only console, menu dismissal, four paths, no-repeat, chord, inactivity, reboot masks, UTC+8, NTC and framebuffer bounds\n");
}
