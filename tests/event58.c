#include <stdint.h>
#include <stdio.h>
#include <assert.h>
#include <string.h>
#include "../kernel/overlay/bsd/dev/gold_scan58.h"
static unsigned le57(const uint8_t *p){unsigned x;memcpy(&x,p,4);return x;}
#include "../loader/event58.h"
int main(void){
 unsigned echo=0x80021000;
 for(unsigned d=16;d<=20;d+=4){uint8_t f[48]={0};f[d+4]=2;f[d+5]=7;memcpy(f+d+8,&echo,4);
 for(unsigned n=0;n<d+16;n++)assert(event_offset58(f,n,2,7,8,echo,0)<0);
 assert(event_offset58(f,d+16,2,7,8,echo,0)==(int)d);
 assert(event_offset58(f,d+16,2,6,8,echo,0)<0);
 assert(event_offset58(f,d+16,2,7,8,echo+4,0)<0);
 assert(event_offset58(f,d+16,2,7,8,echo,36-d)<0);}
 assert(version58(0,0x8a00)&&version58(1,0)&&!version58(0,0)&&!version58(1,1));
 struct gold58_report v={.magic=G58_MAGIC,.stage=6,.reason=3};assert(valid58(&v));v.total=1;assert(!valid58(&v));v.stage=10;v.channels=13;v.reason=0;v.counts[5]=1;assert(valid58(&v));v.strongest[5]=-130;assert(!valid58(&v));
 puts("PASS matched ROM echo, RXD16/20, version masks, stale events, scan handoff");
}
