#include <stdint.h>
#include <stdio.h>
#include <assert.h>
#define G16_SPM 0x10006000u
#define G16_INF 0x10001000u
#define G17_WRAP 0x10026000u
#define G17_CMD (G17_WRAP+0x880)
static unsigned ctrl,id=0x5930,ack,other,timeout,failoff,data,writes;
static unsigned rd32(unsigned a){assert(a<0x18000000);return a==G16_SPM+0x304?0x12:ack;}
static int g17_read(unsigned a,uint16_t *v){*v=a==8?id:a==10?0x5920:a==0x40e?0x5aa5:a==0x1c2e?ctrl:a==0x1c32?(timeout?0:ctrl):other;return 1;}
static void wr32(unsigned a,unsigned v){if(a==G17_WRAP+0x884){assert(v<=1);data=v;return;}assert(a==G17_CMD&&v==((1u<<29)|0x1c2e));writes++;if(data||!failoff)ctrl=data;}
#define g17_wait(x) 1
#define dbg_delay_us(x) ((void)0)
#define out(x) ((void)0)
#define g16_field(x,y) ((void)(y))
#define plog_flush() ((void)0)
#include "../loader/wifi52.h"
int main(void){ack=2;assert(!wifi52_cycle());ack=0;other=1;assert(!wifi52_cycle());other=0;ctrl=1;assert(!wifi52_cycle());ctrl=0;id=0;assert(!wifi52_cycle()&&!writes);id=0x5930;assert(wifi52_cycle()==1&&!ctrl&&writes==2);timeout=1;assert(wifi52_cycle()==2&&!ctrl&&writes==4);timeout=0;failoff=1;assert(wifi52_cycle()==-1&&writes==8);puts("PASS MT6631 supply guards, monitor timeout, restore and abort");}
