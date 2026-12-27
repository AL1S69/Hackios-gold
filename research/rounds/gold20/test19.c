#include <stdio.h>
#include <stdint.h>
#include <assert.h>
#define G18_MOCK 1
#define G19_MOCK 1
static void out(const char *x){(void)x;}
static void out_hex(uint64_t x){(void)x;}
static void out_dec(uint64_t x){(void)x;}
static void plog_flush(void){}
static unsigned us;
static void dbg_delay_us(unsigned x){us+=x;assert(us<50000);}
static uint32_t rd32(uint64_t);
static void wr32(uint64_t,uint32_t);
#include "gold16_probe.h"
#include "gold17_power.h"
#include "mfg0.h"
#include "gpu19.h"
static unsigned mode,con[4],ack,way,prot[3],cg,cmd,gpu,writes,verified;
static uint32_t rd32(uint64_t a){
 if(a>=G18_CON&&a<=G18_CON+12)return con[(a-G18_CON)/4];
 switch(a){
 case G17_STA:return cmd?12:0;case G17_DATA:switch(cmd){case 0x40e:return mode==1?0:0x5aa5;case 8:return 0x5930;case 10:return 0x5920;case 0x1708:case 0x1f2e:return 1;case 0x1728:return 0x43;case 0x1f32:return 3;case 0x172e:return 0x48;case 0x1b4a:return 0x38;case 0x1726:return 0x6c48;case 0x1f36:return 0x3824;default:assert(0);}
 case G18_ACK:case G18_ACK2:return 0xf83a1bc1|ack;
 case G16_TOP+0x50:return 0x1070000;case G16_PLL+0x268:return 0x3f1;case G16_PLL+0x26c:return mode==2?0:0x20f0000;case G16_PLL+0x274:return 0x80000001;
 case G16_INF+0x228:return prot[0];case G16_INF+0x258:return prot[1];case G16_INF+0x724:return prot[2];case G19_WAY:return way;
 case G16_CFG:assert(ack==60&&(way&0x1800)==0x1800);return cg;
 default: assert(a>=G16_GPU && a<=G16_GPU+0x120 && ack==60 && !cg && !prot[0] && !prot[1] && !prot[2] && (way&0x1800)==0x1800);gpu++;
 if(a==G16_GPU)return mode==7?0:0x90930010;
 if(a==G16_GPU+0x100)return mode==8?3:5;
 if(a==G16_GPU+0x14)verified=1;
 return 3;
 }
}
static void wr32(uint64_t a,uint32_t v){
 if(a==G17_CMD){assert(!cmd && v<0x2000);cmd=v;return;}if(a==G17_ACK){assert(cmd&&v==1);cmd=0;return;}
 writes++;
 if(a>=G18_CON&&a<=G18_CON+12){unsigned i=(a-G18_CON)/4;assert(__builtin_popcount(con[i]^v)==1);assert((ack&g19_mask(i))==g19_mask(i));if(mode==4 && i==1)return;con[i]=v;if((v&12)==12)ack|=4<<i;if(!(v&12)){ack&=~(4<<i);if(i==1&&(mode==9||mode==11))prot[0]=prot[1]=0;}if(v&256)con[i]|=4096;else con[i]&=~4096;return;}
 if(a==G19_WAY){assert((v^way)==0x800);assert((v&1)==(way&1));way=v;return;}
 if(a==G16_CFG+4||a==G16_CFG+8){assert(v==1&&ack==60);if(mode!=6)cg=a==G16_CFG+4;return;}
 assert(ack==12);switch(a-G16_INF){case 0x2a0:assert(v==0x600000);prot[0]|=v;break;case 0x2a8:assert(v==0x200000);prot[1]|=v;break;case 0x714:assert(v==0x60||v==0x80);prot[2]|=v;break;case 0x2a4:prot[0]&=~v;break;case 0x2ac:prot[1]&=~v;break;case 0x718:if(mode!=5)prot[2]&=~v;break;default:assert(0);}
}
int main(void){for(mode=0;mode<=13;mode++){
 us=ack=gpu=writes=cmd=verified=0;way=mode==3?0:mode==10?0x1801:mode==11?0x1001:mode==12?0x1803:mode==13?0xffffffff:0x1000;cg=1;prot[0]=prot[1]=0;prot[2]=0xe0;for(unsigned i=0;i<4;i++)con[i]=G18_OFF;
 int r=g19_probe();if((mode>=1&&mode<=3)||mode>=12)assert(!writes&&!r);else if(mode==9||mode==11)assert(r==1);else assert(r==-1);
 if(mode>=1&&mode<=6)assert(!gpu);if(mode==7)assert(gpu==1);if(mode==0||mode==9||mode==8)assert(verified);
 if(mode==10||mode==11)assert(verified && way==0x1001 && gpu==8);if(mode!=4)assert(ack==0);printf("case %u: writes=%u GPU_reads=%u result=%d\n",mode,writes,gpu,r);
}}
