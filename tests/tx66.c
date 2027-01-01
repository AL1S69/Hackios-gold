#include <stdio.h>
#include <assert.h>
#include <string.h>
#define WF_TOKEN_BASE 0x100u
#include "../kernel/overlay/bsd/dev/gold_tx66.h"
int main(void){
 struct tx66_pool t={0};
 for(unsigned n=0;n<8192;n++){
  int i=reserve66(&t);assert(i>=0);unsigned token=i+WF_TOKEN_BASE;
  unsigned char p[12]={12,0,1,0xc0,0,0,n%4,0};unsigned j=n%4==3?10:8;p[j]=token;p[j+1]=token>>8;
  assert(report66(&t,p,11)&&t.busy==1);assert(report66(&t,p,12)&&!t.busy);assert(report66(&t,p,12)&&t.stale==n+1);
 }
 for(unsigned i=0;i<G66_TOKENS;i++)assert(reserve66(&t)>=0);
 assert(reserve66(&t)==-1&&t.busy==G66_TOKENS);
 unsigned char q[16]={16,0,1,0xc0,0,0,3,0,0,0,0,128,0,0,1,1};assert(report66(&t,q,sizeof q)&&t.busy==255);
 assert(reserve66(&t)==1);q[3]=0x40;assert(!report66(&t,q,sizeof q));
 puts("PASS 8192 TX completion cycles, V0-3, truncated, duplicate, exhausted and pair reports");
}
