#include <stdint.h>
#include <assert.h>
#include <stdio.h>
#include <string.h>
static unsigned mode,pending,regno,commands,acks,flags,waits;
static void out(const char *s){(void)s;}
static void plog_flush(void){}
static void out_dec(unsigned v){(void)v;}
static void g16_field(const char *s,unsigned v){if(strstr(s,"supply flags"))flags=v;}
static void dbg_delay_us(unsigned v){waits+=v;}
static uint32_t rd32(uint32_t);
static void wr32(uint32_t,uint32_t);
#include "gold17_power.h"
static void wr32(uint32_t a,uint32_t v){
 if(a==G17_CMD){assert(!pending && v<=0x1f36 && !(v&1));regno=v;commands++;pending=1;}
 else {assert(a==G17_ACK && pending && v==1);pending=0;acks++;}
}
static uint32_t rd32(uint32_t a){
 if(a==G17_STA)return mode==1?12:mode==2?0:pending?12:0;
 assert(a==G17_DATA && pending);
 switch(regno){case 0x040e:return mode==3?0:0x5aa5;case 8:case 10:return 0x5900;
 case 0x1726:return mode==5?0:mode==6&&commands>12?30:28;
 case 0x1f36:return 40<<8;default:return mode==4?0:1;}
}
int main(void){
 uint16_t val=0;for(unsigned i=0;i<65536;i++)if(i!=0x40e && i!=8 && i!=10 && i!=0x1708 && i!=0x1726 && i!=0x1728 && i!=0x172e && i!=0x1f2e && i!=0x1f32 && i!=0x1f36 && i!=0x1b4a)assert(!g17_read(i,&val));
 assert(commands==0);assert(g17_uv(0,72)==850000 && g17_uv(1,56<<8)==850000);
 for(mode=0;mode<=6;mode++){
  pending=commands=acks=waits=0;flags=99;int ok=g17_probe("mock");
  assert(waits<=1000);if(mode==1||mode==2||mode==3){assert(!ok && commands==(mode==1?0:1) && acks==(mode==3));}
  else {assert(ok && commands==20 && acks==20 && flags==(mode==4?3:mode==5?16:mode==6?4:0));}
 }
 puts("PASS: register allowlist, busy, timeout, wrong DEW, off, range, unstable, OPP44 and OPP0");
}
