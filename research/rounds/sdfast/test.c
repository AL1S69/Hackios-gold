#include <assert.h>
#include <stdint.h>
#include <stdio.h>
#include <string.h>
#define SD_SYS_BYTES 2527547392ULL
#define SD_SYS_LBA 0x3000000ull
static uint64_t buf[2*1024*1024/8];
#define SYSTEM_PA ((uintptr_t)buf)
static unsigned sd_burst,mode,ncalls;
static uint64_t ticks;
static void out(const char*s){(void)s;}
static void out_dec(uint64_t v){(void)v;}
static int gold_narrow(void){return 1;}
static int gold_wide(void){return mode!=6;}
static int gold_elapsed(void){return 20;}
static uint64_t dbg_ticks(void){return ticks;}
static uint64_t dbg_freq(void){return 13000000;}
static int sd_read(uint64_t lba,unsigned blocks,void *p){
 assert(lba>=SD_SYS_LBA && lba+blocks<=SD_SYS_LBA+SD_SYS_BYTES/512);
 ncalls++;ticks+=blocks*100+(mode==1?0:1500);
 if(sd_burst && mode!=1 && (mode!=4 || lba<SD_SYS_LBA+2048))ticks-=blocks*20;
 if(mode==4 && sd_burst && lba>=SD_SYS_LBA+2048)ticks+=blocks*20;
 if(mode==3 && sd_burst)return 0;
 if(p)for(unsigned k=0;k<blocks;k++)memset((uint8_t*)p+k*512,(lba+k)%251,512);
 if(mode==2 && sd_burst && p)((uint8_t*)p)[0]^=1;
 return 1;
}
#include "fast.h"
int main(void){
 for(mode=0;mode<5;mode++){int n=sd_tune();assert(!sd_burst);assert(n==(mode==0?2:mode==1?0:mode==4?1:-1));}
 for(unsigned i=0;i<PROFILE_N;i++){
  uint64_t done=0;ncalls=0;while(done<SD_SYS_BYTES){unsigned n=profiles[i].blocks;if(n>(SD_SYS_BYTES-done)/512)n=(SD_SYS_BYTES-done)/512;assert(n&&sd_bulk(SD_SYS_LBA+done/512,n,NULL,i));done+=n*512;}
  assert(done==SD_SYS_BYTES);printf("profile %u: %u commands\n",i,ncalls);
 }
 assert(!sd_bulk(SD_SYS_LBA-1,1,NULL,0));assert(!sd_bulk(SD_SYS_LBA+SD_SYS_BYTES/512,1,NULL,0));
 int w=1;unsigned i=2;assert(sd_recover(&w,&i)&&w&&i==0);assert(sd_recover(&w,&i)&&!w);assert(!sd_recover(&w,&i));
 mode=6;w=1;i=3;assert(sd_recover(&w,&i)&&!w&&!i);puts("PASS speed selection, mismatch, timeout, tail, bounds, fallback");
}
