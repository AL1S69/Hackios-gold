#include <stdio.h>
#include <assert.h>
#include <string.h>
#include "../userland/gold/dns63.h"
#include "../userland/gold/resolve65.h"
int main(void){
 unsigned char data[100]={0x12,0x34,0x81,0x80,0,1,0,1};
 memcpy(data+12,question63,sizeof question63);
 unsigned char a[]={192,12,0,1,0,1,0,0,0,30,0,4,192,0,2,1};
 unsigned pos=12+sizeof question63,n=pos+sizeof a;memcpy(data+pos,a,sizeof a);
 for(unsigned i=0;i<n;i++)assert(reply63(data,i,0x1234)!=0);
 assert(reply63(data,n,0x1234)==0);assert(reply63(data,n,0x1235)<0);
 unsigned char ips[2][4];assert(addresses65(data,n,0x1234,ips)==1&&ips[0][3]==1);
 data[n-4]=127;assert(!addresses65(data,n,0x1234,ips));data[n-4]=192;
 data[3]=0x83;assert(reply63(data,n,0x1234)==1003);data[3]=0x80;
 data[pos+1]=pos;assert(reply63(data,n,0x1234)<0);puts("PASS DNS response id, question, A record and bounds");
}
