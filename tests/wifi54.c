#include <stdint.h>
#include <stdio.h>
#include <assert.h>
#define MOCK54 1
#define G16_SPM 0x10006000u
#define G16_INF 0x10001000u
#define G17_WRAP 0x10026000u
#define G17_CMD (G17_WRAP+0x880)
static unsigned a,b,pwr=0x12,rst,p0,p1,data,sel=0xd00,vote,fault,writes,steps;
static unsigned rd32(unsigned addr){
 switch(addr){case 0x1000f804:return 0x10401425;case 0x10007018:return rst;case G16_SPM:return 1;
 case G16_SPM+0x304:return pwr;case G16_SPM+0x16c:return (pwr&12)==12?2:0;
 case G16_SPM+0x170:return (pwr&12)==12&&fault!=3?2:0;
 case G16_SPM+0x178:return pwr==13&&fault!=4?2:0;
 case G16_INF+0x220:return p0;case G16_INF+0x250:return p1;
 case G16_INF+0x228:return 0xe60c1006|(fault==2?0:p0);case G16_INF+0x258:return 0x119f0400|p1;
 case G16_INF+0x380:case G16_INF+0x388:return 0;default:assert(0);return 0;}}
static int g17_read(unsigned reg,uint16_t *v){switch(reg){
 case 8:*v=0x5930;break;case 10:*v=0x5920;break;case 0x40e:*v=0x5aa5;break;
 case 0x1c2e:case 0x1c32:*v=a;break;case 0x1be2:*v=b;break;case 0x1be6:*v=fault==1?0:b;break;
 case 0x1bf4:*v=vote;break;case 0x1f98:*v=sel;break;default:*v=0;}return 1;}
static void wr32(unsigned addr,unsigned v){writes++;switch(addr){
 case G17_WRAP+0x884:assert(v<=1);data=v;break;
 case G17_CMD:assert(pwr==0x12);if(v==((1u<<29)|0x1c2e)){assert(!b);a=data;}else{assert(v==((1u<<29)|0x1be2)&&a);if(data||fault!=5)b=data;}break;
 case 0x10007018:assert(pwr==0x12&&v>>24==0x88);rst=v&0xffffff;break;
 case G16_INF+0x2a0:p0|=v;break;case G16_INF+0x2a8:p1|=v;break;
 case G16_INF+0x2a4:assert(pwr==0x12);p0&=~v;break;case G16_INF+0x2ac:assert(pwr==0x12);p1&=~v;break;
 case G16_SPM+0x304:assert(a&&b&&(rst&4096)&&(p0&0x46000)==0x46000&&(p1&1024));
 if(!fault){unsigned trace[]={22,30,14,12,13,15,14,30,26,18};assert(steps<10&&trace[steps++]==v);}pwr=v;break;default:assert(0);}}
#define g17_wait(x) 1
#define dbg_delay_us(x) ((void)0)
#define out(x) ((void)0)
#define g16_field(x,y) ((void)(y))
#define plog_flush() ((void)0)
#include "../loader/wifi52.h"
#include "../loader/wifi54.h"
int main(void){(void)wifi52_cycle;sel=0xe00;assert(!wifi54_cycle());sel=0xd00;vote=0x8000;assert(!wifi54_cycle()&&!writes);vote=0;
 for(fault=0;fault<=4;fault++){
  steps=0;int rc=wifi54_cycle();assert(rc==(fault==0?3:fault==1?1:2));assert(!a&&!b&&!p0&&!p1&&!rst&&pwr==0x12);if(!fault)assert(steps==10);
 }
 assert(wifi54_cycle()==-1&&a&&b);puts("PASS G54 shared vote, selector, ten SPM transitions, bus timeout, split ACK, TOP timeout and unsafe restore");}
