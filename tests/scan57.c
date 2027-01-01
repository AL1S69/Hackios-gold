#include <stdint.h>
#include <assert.h>
#include <stdio.h>
#include <string.h>
#define memcmp_n memcmp
#include "../loader/scan57.h"
static void store(unsigned char *p,unsigned x){memcpy(p,&x,4);}
int main(int argc,char **argv){
 uint8_t block[23000]={0};store(block,1);store(block+3080,0x99999999);store(block+3084,2);store(block+3088,1);
 store(block+8,0xb0d00000);store(block+16,0x8800000);assert(memory57(block,sizeof block));
 store(block+3096,DMA57);store(block+3104,4096);assert(!memory57(block,sizeof block));
 store(block+3104,0);store(block+16,4096);assert(!memory57(block,sizeof block));
 if(argc>1){FILE *fp=fopen(argv[1],"rb");assert(fp);unsigned n=fread(block,1,sizeof block,fp);fclose(fp);assert(memory57(block,n));for(unsigned i=0;i<3096;i++)assert(!memory57(block,i));}
 uint8_t req[1188];request57(req,1);assert(req[2]==0 && req[5]==0 && req[158]==4 && req[159]==13 && req[185]==13);
 uint8_t done[5]={1,0,0,0,13};assert(done57(done,5,1)&&!done57(done,4,1)&&!done57(done,5,2));done[4]=0;assert(!done57(done,5,1));
 uint8_t p[128]={0};p[0]=57;p[3]=0x40;p[5]=6;p[16]=0x80;p[32]=2;p[54]=3;p[55]=1;p[56]=6;
 for(unsigned i=0;i<57;i++)beacon57(p,i);
 assert(count57==0);beacon57(p,sizeof p);beacon57(p,sizeof p);assert(count57==1&&hits57[0].ch==6);
 p[33]=2;p[55]=2;beacon57(p,sizeof p);assert(count57==1);p[55]=1;
 for(int i=0;i<100;i++){p[33]=i;beacon57(p,sizeof p);}assert(count57==64);
 count57=0;memmove(p+20,p+16,41);memset(p+16,0,4);p[0]=61;
 beacon_layout59(p,61,16);beacon_layout59(p,60,20);assert(count57==0);
 beacon_layout59(p,61,20);assert(count57==1&&hits57[0].ch==6);
 puts("PASS free RAM boundaries, reserved overlap, RXD16/20, passive channels, truncated/duplicate beacons and stale scan events");
}
