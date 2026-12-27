#include <stdint.h>
#include <assert.h>
#include <stdio.h>
#include <string.h>
#define G16_GPU 0x13000000u
#define SYSTEM_PA 0x108000000ull
#define J20_SIM 1
#define J20_SYNC() ((void)0)
static uint64_t mem[2560];
#define J20_MEM ((volatile uint64_t*)mem)
static uint32_t regs[4096],mode,starts,resets,delay;
static int g19_ready(uint32_t way){return way==0x1801 && mode!=8;}
static int g18_rail_ok(void){return mode!=9;}
static void dbg_delay_us(unsigned n){delay+=n;assert(delay<=400000);}
static void g16_field(const char *s,uint32_t v){(void)s;(void)v;}
static void out(const char *s){(void)s;}
static void plog_flush(void){}
#define R(x) regs[(x)/4]
static uint32_t rd32(unsigned a){assert(a>=G16_GPU&&a<G16_GPU+0x4000);return R(a-G16_GPU);}
static void g19_write(unsigned a,unsigned v){
 unsigned off=a-G16_GPU;assert(off<0x4000);R(off)=v;
 if(off==0x24)R(0x20)&=~v;
 if(off==0x30){resets++;memset(regs,0,sizeof(regs));R(0)=0x90930010;if(mode!=1&&!(mode==7&&resets==2))R(0x20)=256;}
 if(off==0x190&&mode!=2)R(0x150)=R(0x160)=1;
 if(off==0x180)R(0x140)=5;
 if(off==0x2418&&mode==3)R(0x2428)=1;
 if(off!=0x18e0)return;
 starts++;assert(v==1 && R(0x18c0)==0x100000 && !R(0x18c4) && R(0x18d0)==5 && R(0x2430)==0x42000006);
 uint64_t pa=((uint64_t)R(0x2404)<<32)|R(0x2400);
 for(int level=0;level<4;level++){
  assert(pa==SYSTEM_PA+4096u*level);unsigned ix=(R(0x18c0)>>(level==3?12:level==2?21:30))&511;
  for(unsigned j=0;j<512;j++)if(j!=ix)assert(mem[level*512+j]==2);
  uint64_t p=mem[level*512+ix];assert((p&3)==3);pa=p&0xfffffff000ull;
 }
 assert(pa==SYSTEM_PA+0x4000);volatile uint32_t *job=(volatile uint32_t*)&mem[2048];
 assert(job[4]==0x10004&&job[8]==0x100800&&job[9]==0&&job[10]==6&&job[12]==0x47503230);
 if(mode==4){R(0x2000)=1;return;}if(mode==5)return;
 R(0x1000)=2;if(mode!=6)job[512]=job[12];if(mode==10)job[511]=0;if(mode==11)mem[1]=3;
}
#include "job20.h"
int main(void){for(mode=0;mode<=12;mode++){
 memset(regs,0,sizeof(regs));if(mode==12)R(0x18e0)=1;delay=starts=resets=0;
 int r=j20_run(0x1801);assert(r==(!mode?1:mode==1||mode==7||mode==8||mode==9||mode==12?-1:0));
 assert(starts==(!mode||(mode>=4&&mode<=7)||mode==10||mode==11));
 }puts("PASS 13 mock paths: 4-level walk, v9 descriptor, IRQ, timeout, reset, busy, rail, canary and PTE corruption");}
