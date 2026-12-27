from pathlib import Path
import subprocess as sp,sys
s=Path(sys.argv[1],'redwood_emmc.c').read_text()
body=s[s.index('static bool gold36_range'):s.index('static bool\nsd_read_retrying')]
body2=s[s.index('static void\nsd_strategy'):s.index('static int\nsd_ioctl')]
pre='''#include <stdint.h>
#include <stdlib.h>
#include <stdbool.h>
#include <stdio.h>
#include <string.h>
#include <errno.h>
#include <assert.h>
#define SD_IMAGE_LBA 50331648ull
#define SD_IMAGE_BYTES 2527547392ull
#define SD_MAX_BLOCKS 256u
#define SD_WINDOW_BLOCKS 256u
#define B_READ 1
#define lck_mtx_lock(x) ((void)0)
#define lck_mtx_unlock(x) ((void)0)
#define redwood_host_keep_add(...) ((void)0)
static bool sd_card_ready=true;
static const char *sd_failed;
static uint64_t sd_blocks=SD_IMAGE_BYTES/512,sd_lba=SD_IMAGE_LBA,sd_window_lba=~0ull,sd_next_lba=~0ull,sd_reads,sd_total_blocks;
static uint32_t sd_window_blocks,sector[128],calls;
static uint8_t sd_window[131072] __attribute__((aligned(64)));
struct buf{uint64_t block;uint32_t n;unsigned char *data;int flags,err,resid,completed;};typedef struct buf *buf_t;
#define buf_blkno(b) ((b)->block)
#define buf_flags(b) ((b)->flags)
#define buf_count(b) ((b)->n)
#define buf_dataptr(b) ((b)->data)
#define buf_seterror(b,v) ((b)->err=(v))
#define buf_setresid(b,v) ((b)->resid=(v))
#define buf_biodone(b) ((b)->completed++)
'''
mock='''static FILE *image;
static bool sd_read_retrying(uint64_t lba,uint32_t n,uint32_t *p){assert(gold36_range(lba,n));calls++;assert(!fseek(image,(lba-SD_IMAGE_LBA)*512,SEEK_SET));return fread(p,512,n,image)==n;}
int main(int argc,char **argv){image=fopen(argv[1],"rb");assert(image);assert(!gold36_range(0,1)&&!gold36_range(sd_lba-1,8)&&!gold36_range(sd_lba+sd_blocks-1,2)&&!gold36_range(~0ull,1));
static unsigned char mem[262146],want[262145];struct buf b={0,4096,mem,0};sd_strategy(&b);assert(b.err==EROFS&&!calls);b=(struct buf){sd_blocks,512,mem,1};sd_strategy(&b);assert(!b.err&&b.resid==512&&!calls);
for(unsigned i=0;i<1500;i++){unsigned n=(i%4==0)?4096:((unsigned)rand()%262144+1);unsigned block=i<200?i*8:rand()%4700000;unsigned off=i%11==0?1:0;b=(struct buf){block,n,mem+off,1};sd_strategy(&b);assert(!b.err&&!b.resid&&b.completed==1);assert(!fseek(image,(long)block*512,SEEK_SET));assert(fread(want,1,n,image)==n&&!memcmp(mem+off,want,n));}
fclose(image);puts("PASS 1500 aligned, unaligned, random, sequential reads vs local APFS fixture; EROFS and boundary checks");}
'''
Path('check.c').write_text(pre+body+mock[:mock.index('int main')]+body2+mock[mock.index('int main'):]);sp.run(['gcc','-O2','-fsanitize=undefined','-fno-sanitize-recover=all','check.c','-o','check'],check=True);sp.run(['./check','/home/builder/hakios/gold-hakios/userland/system.apfs'],check=True)
