#include <stdint.h>
#include <stdbool.h>
#include <assert.h>
#include <stdio.h>
#define MOCK44 1
#define G16_INF 0x10001000u
#define G16_SPM 0x10006000u
#define G16_TOP 0x10000000u
static unsigned active,reg,mask,initial,writes,block,timeout,gate,bad;
static uint32_t rd32(uint32_t a){if(a==G16_INF+0x228 || a==G16_INF+0x258 || a==G16_INF+0x724)return block?0:0xffffff;
 if(a==G16_TOP+0x80 || a==G16_TOP+0x90)return gate?0x80000080:0;
 if(a==G16_SPM+0x16c||a==G16_SPM+0x170)return bad?~0u:!timeout&&(reg&12)==12?mask:0;
 assert(a==active);return reg;}
static void wr32(unsigned a,unsigned v){assert(a==active && (v&~12u)==initial);unsigned seq[]={4,12,8,0};assert(writes<4 && (v&12)==seq[writes++]);reg=v;}
#define dbg_delay_us(x) ((void)0)
#define out(x) ((void)0)
#define g16_field(x,y) ((void)0)
#define plog_flush() ((void)0)
#include "power44.h"
static unsigned sel,en,mon,wrong,failed,ms,wraddr,wdata,count;
static bool wait_wrap(unsigned x){return true;}
static void wrap_cmd(unsigned a,unsigned v){if(a==0x884){wdata=v;return;}assert(a==0x880);wraddr=v&65535;assert(v==(1u<<29|wraddr));count++;if(wraddr==0x1fae){assert(en==0);sel=wdata;}else{assert(wraddr==0x1d52);en=wdata;}}
static bool sample_pmic(unsigned a,unsigned *v){*v=a==8?(wrong?0:0x5930):a==0x1fae?sel:a==0x1d52?en:mon?0:en;return !failed;}
#define delay(x) ((void)0)
static void IOSleep(unsigned x){assert(en==1&&sel==0xb00);ms+=x;}
#define redwood_host_keep_add(...) ((void)0)
#include "vibr44.h"
int main(){for(int i=0;i<=1;i++){
 active=G16_SPM+(i?0x358:0x304);mask=i?1<<22:2;reg=initial=i?0x1112:0x12;writes=0;
 block=1;assert(domain44(i)==0&&!writes);block=0;bad=1;assert(!domain44(i)&&!writes);bad=0;
 if(i){gate=1;assert(!domain44(i)&&!writes);gate=0;}
 assert(domain44(i)==1&&writes==4&&reg==initial);writes=0;timeout=1;assert(domain44(i)==2&&writes==4&&reg==initial);timeout=0;}
 sel=0x900;wrong=1;vibr37();assert(!count);wrong=0;failed=1;vibr37();assert(!count);failed=0;en=1;vibr37();assert(!count);en=0;
 for(sel=0;sel<65536;sel++)if(sel!=0x900 && sel!=0xb00){vibr37();assert(!count);}
 sel=0x900;for(int i=0;i<6;i++){vibr37();assert(en==0&&sel==0x900&&ms==80+i*45&&pulse37==(i<5));}
 hits41=0;mon=1;ms=0;vibr37();assert(!ms&&!en&&!pulse37&&sel==0x900);assert(!write44(0x1fae,0xd00)&&!write44(0x123,1));puts("PASS motor whitelist, monitor failure, timing, restore, power guards, ACK and rollback");}
