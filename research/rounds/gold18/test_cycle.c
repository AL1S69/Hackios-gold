#include <stdint.h>
#include <assert.h>
#include <stdio.h>
#define G18_MOCK 1
static uint32_t con, ack1,ack2,writes,elapsed,mode,reads;
static uint32_t rd32(uint64_t a);
static void wr32(uint64_t a,uint32_t v);
static void out(const char *s){(void)s;}
static void out_hex(uint64_t v){(void)v;}
static void out_dec(uint64_t v){(void)v;}
static void plog_flush(void){}
static void dbg_delay_us(unsigned us){elapsed+=us;assert(elapsed<20000);}
#include "gold16_probe.h"
#include "gold17_power.h"
#include "mfg0.h"
static uint32_t cmd;
static uint32_t rd32(uint64_t a){
 switch(a){
 case G17_STA:return cmd?12:0;
 case G17_DATA:
 switch(cmd){case 0x40e:return mode==1?0:0x5aa5;case 8:return 0x5930;case 10:return 0x5920;
 case 0x1708:case 0x1f2e:return 1;case 0x1728:return 0x43;case 0x1f32:return 3;
 case 0x172e:return 0x48;case 0x1b4a:return 0x38;case 0x1726:reads++;return mode==2 || (mode==8&&reads==2) || (mode==9&&reads==3)?0:0x6c48;
 case 0x1f36:return 0x3824;default:assert(0);}
 case G18_CON:return con;
 case G18_ACK:return 0xf83a1bc1|ack1;
 case G18_ACK2:return 0xf83a1bc1|ack2;
 case G16_SPM+0x30c:case G16_SPM+0x310:case G16_SPM+0x314:return 0x1112;
 case G16_TOP+0x50:return 0x1070000;case G16_PLL+0x268:return 0x3f1;case G16_PLL+0x26c:return mode==3?0:0x20f0000;case G16_PLL+0x274:return 0x80000001;
 case G16_INF+0x228:return 0xe60c1006;case G16_INF+0x258:return 0x119f0400;case G16_INF+0x724:return 0xe5;
 case G16_INF+0x220:case G16_INF+0x250:case G16_INF+0x710:return 0;
 default:assert(0);return 0;
 }
}
static void wr32(uint64_t a,uint32_t v){
 if(a==G17_CMD){assert(!cmd && v<0x2000);cmd=v;return;}if(a==G17_ACK){assert(cmd&&v==1);cmd=0;return;}
 assert(a==G18_CON && __builtin_popcount(con^v)==1);writes++;
 if(mode==4)return;
 con=v;
 if((v&12)==12){ack1=4;ack2=mode==5?0:4;}
 if(!(v&12)){ack1=ack2=0;}
 if(!(v&256)&&mode!=6)con&=~4096u;
 if((v&256)&&mode!=7)con|=4096;
}
int main(void){
 for(mode=0;mode<10;mode++){
  con=G18_OFF;ack1=ack2=cmd=elapsed=writes=reads=0;
  int result=g18_cycle();assert(result==(mode==0?1:mode==7||mode==9?-1:0));
  if(mode==1||mode==2||mode==3||mode==8)assert(writes==0);
  if(!mode)assert(writes==12);
  if(result>=0)assert(con==G18_OFF&&!ack1&&!ack2);
 }
 puts("PASS 10 paths: power cycle, ID, rails, clock, ignored write, split ACK, SRAM timeout, rollback failure, unstable and postcheck");
}
