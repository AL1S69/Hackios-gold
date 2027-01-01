#include <assert.h>
#include <stdio.h>
#include "../kernel/overlay/bsd/dev/gold_flow62.h"
int main(void){struct flow62 c={0};unsigned char p[60]={0};p[12]=8;p[14]=0x45;p[17]=40;p[23]=6;p[36]=1;p[37]=187;p[47]=2;
 for(unsigned i=0;i<54;i++)classify62(&c,p,i);
 assert(!c.tcp);classify62(&c,p,54);assert(c.tcp==1&&c.https==1&&c.syn==1);
 p[21]=5;classify62(&c,p,54);assert(c.tcp==1);p[21]=0;p[23]=17;p[36]=0;p[37]=53;classify62(&c,p,54);assert(c.dns==1);p[37]=67;classify62(&c,p,54);assert(c.dhcp==1);p[13]=6;classify62(&c,p,42);assert(c.arp==1);puts("PASS bounded network counters");}
