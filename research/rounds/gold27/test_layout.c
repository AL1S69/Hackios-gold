#include <assert.h>
#include <stdint.h>
#include <stdio.h>
#include <string.h>
#include "layout.h"
int main(void){uint8_t b[512]={0};assert(fread(b+446,1,66,stdin)==66);assert(gv_mbr(b));for(unsigned i=446;i<512;i++){b[i]^=1;assert(!gv_mbr(b));b[i]^=1;}
memset(b,0,sizeof b);memcpy(b,gv_label,sizeof gv_label);assert(gv_label_ok(b));b[5]^=1;assert(!gv_label_ok(b));
assert(!gv_range(0,0)&&!gv_range(0,512)&&!gv_range(~0ull-4095,4096)&&!gv_range(GV_LIMIT,4096)&&!gv_range(GV_LIMIT/2-4096,8192));
for(uint64_t i=0;i<GV_LIMIT;i+=4096){assert(gv_range(i,4096));assert(GV_FIRST+i/512+8<=GV_END);}assert(GV_END==50331648);puts("PASS MBR, label, alignment, overflow, 1048576 block addresses and slot separation");}
