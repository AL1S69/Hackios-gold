#include <stdint.h>
#include <stdio.h>
#include <assert.h>
#define MOCK54 1
#define G16_SPM 0x10006000u
#define G16_INF 0x10001000u
#define G17_WRAP 0x10026000u
#define G17_CMD (G17_WRAP+0x880)
static unsigned a,b,pwr=0x12,rst,p0,p1,data,sel=0xd00,vote,fault,writes,steps;
static unsigned pin[4],peri,reads;
static unsigned rd32(unsigned addr){
 switch(addr){
 case 0x10005480:return pin[0];case 0x10005490:return pin[1];case 0x11ea0000:return pin[2];case 0x11ea0010:return pin[3];case 0x10003314:return peri;
 case 0x18007000:assert(pwr==13&&!p0&&!p1&&peri==1);return fault==6?0:0x30000;
 case 0x180b1010:assert(fault!=6&&pwr==13&&!p0&&!p1);reads++;return fault==7?0:0x100a0000;
 case 0x18002000:case 0x18002004:assert(reads==2);return 1;
 case 0x1000f804:return 0x10401425;case 0x10007018:return rst;case G16_SPM:return 1;
 case G16_SPM+0x304:return pwr;case G16_SPM+0x16c:return (pwr&12)==12?2:0;
 case G16_SPM+0x170:return (pwr&12)==12&&fault!=3?2:0;
 case G16_SPM+0x178:return pwr==13&&fault!=4?2:0;
 case G16_INF+0x220:return p0;case G16_INF+0x250:return p1;
 case G16_INF+0x228:if((fault==8||fault==9)&&pwr==12)return 0xe60c1006u;return (pwr==13?0xe6ec5cc6u:0xe60c1006u)|(fault==2?0:p0);case G16_INF+0x258:return (pwr==13?0x11ff0000u:0x119f0400u)|p1;
 case G16_INF+0x380:case G16_INF+0x388:return 0;default:assert(0);return 0;}}
static int g17_read(unsigned reg,uint16_t *v){switch(reg){
 case 8:*v=0x5930;break;case 10:*v=0x5920;break;case 0x40e:*v=0x5aa5;break;
 case 0x1c2e:case 0x1c32:*v=a;break;case 0x1be2:*v=b;break;case 0x1be6:*v=fault==1?0:b;break;
 case 0x1bf4:*v=vote;break;case 0x1f98:*v=sel;break;default:*v=0;}return 1;}
static void wr32(unsigned addr,unsigned v){writes++;switch(addr){
 case 0x10005480:pin[0]=v;break;case 0x10005490:pin[1]=v;break;case 0x11ea0000:pin[2]=v;break;case 0x11ea0010:pin[3]=v;break;
 case 0x10003314:peri=v;break;case 0x18007000:assert(v==0x30000&&pwr==13&&!p0&&!p1);break;
 case G17_WRAP+0x884:assert(v<=1||v==0xd00||v==0xf00);data=v;break;
 case G17_CMD:assert(pwr==0x12);if(v==((1u<<29)|0x1f98)){assert(!a&&!b&&!vote);sel=data;}else if(v==((1u<<29)|0x1c2e)){assert(!b);a=data;}else{assert(v==((1u<<29)|0x1be2)&&a);if(data||fault!=5)b=data;}break;
 case 0x10007018:assert(pwr==0x12&&v>>24==0x88);rst=v&0xffffff;break;
 case G16_INF+0x2a0:p0|=v;break;case G16_INF+0x2a8:p1|=v;break;
 case G16_INF+0x2a4:assert(pwr==0x12||pwr==13);p0&=~v;break;case G16_INF+0x2ac:assert(pwr==0x12||pwr==13);p1&=~v;break;
 case G16_SPM+0x304:assert(a&&b&&(rst&4096)&&(p0&0x46000)==0x46000&&(p1&1024));
 if(!fault){unsigned trace[]={22,30,14,12,13,15,14,30,26,18};assert(steps<10&&trace[steps++]==v);}if(fault!=9||v!=13)pwr=v;break;default:assert(0);}}
#define g17_wait(x) 1
#define dbg_delay_us(x) ((void)0)
#define out(x) ((void)0)
#define g16_field(x,y) ((void)(y))
#define plog_flush() ((void)0)
#include "../loader/wifi52.h"
#include "../loader/wifi54.h"
int main(void){(void)wifi52_cycle;sel=0xe00;assert(!wifi54_cycle());sel=0xd00;vote=0x8000;assert(!wifi54_cycle()&&!writes);vote=0;
 for(fault=0;fault<=7;fault++){
  if(fault==5)continue;
  sel=0xf00;steps=reads=0;int rc=wifi54_cycle();assert(rc==(fault==1?1:fault==2||fault==3?2:fault>=6?3:4));
  assert(!a&&!b&&!p0&&!p1&&!rst&&pwr==0x12&&sel==0xf00&&!peri&&!pin[0]&&!pin[1]&&!pin[2]&&!pin[3]);if(!fault)assert(steps==10);
 }
 /* G55 replay: transient RDY drops with ISO cleared, before RST_B.
  * Also simulate RST_B rejected with both SPM ACK bits still high. */
 fault=8;reads=0;rst=4096;assert(wifi54_cycle()==4&&reads==2&&rst==4096&&sel==0xf00&&!a&&!b&&pwr==18);
 fault=9;reads=0;assert(wifi54_cycle()==2&&!reads&&pwr==18&&!a&&!b&&sel==0xf00&&!p0&&!p1&&rst==4096);rst=0;
 fault=5;reads=0;assert(wifi54_cycle()==-1&&a&&b&&sel==0xd00);puts("PASS G56 selector restore, dual ACK, mux, clock and chip ID gates, rollback");}
