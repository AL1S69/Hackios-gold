#include <stdint.h>
#include <stdio.h>
#include <assert.h>
static uint32_t rd32(uint64_t);
static void out(const char *s){(void)s;}
static void out_hex(uint64_t x){(void)x;}
static void plog_flush(void){}
#include "gold16_probe.h"
static unsigned cfg,gpu,mode,rounds;
static uint32_t rd32(uint64_t a){
 if(a==G16_SPM+0x16c){rounds++;return mode==1 || (mode==6&&rounds==3)?0:0x3c;}
 if(a==G16_SPM+0x170)return mode==2?0:0x3c;
 if(a>=G16_SPM+0x308 && a<=G16_SPM+0x314)return 13;
 if(a==G16_INF+0x228 || a==G16_INF+0x258 || a==G16_INF+0x724)return mode==3?~0u:0;
 if(a==G16_TOP+0x50)return 0x40000;
 if(a==G16_PLL+0x268 || a==G16_PLL+0x274)return 1;
 if(a==G16_PLL+0x26c)return mode==7?rounds:123;
 if(a==G16_CFG){cfg++;return mode==4;}
 assert(a>=G16_GPU && a<=G16_GPU+0x120);gpu++;return mode==5?0:0x90930000;
}
int main(void){
 for(mode=0;mode<8;mode++){
  cfg=gpu=rounds=0;g16_probe("mock");
  if(mode==0)assert(gpu==7);else if(mode==5)assert(gpu==2);else assert(!gpu);
  if(mode==1||mode==2||mode==3||mode==7)assert(!cfg);
 }
 struct g16_state v;mode=0;g16_take(&v);assert(!g16_blocked(&v));
 for(unsigned i=0;i<4;i++) for(unsigned j=0;j<=12;j++)if((1u<<j)&0x111f){v.con[i]^=1u<<j;assert(g16_blocked(&v)&2);v.con[i]^=1u<<j;}
 v.pll=0;assert(g16_blocked(&v)&16);v.pll=1;v.mux|=1u<<23;assert(g16_blocked(&v)&8);
 puts("PASS: 8 probe paths, all 4 MFG domains, PLL and mux guards");
}
