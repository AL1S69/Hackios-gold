/* Before XNU: only use the live LK free list, not Android's recycled LK heap.
 * Reserve two disjoint 16MiB-aligned regions until the CONN island is off. */
static int staged57;
#include "gold_soc22.h"
#include "wmt57.h"
#include "pdma57.h"
struct blob57 {unsigned off,size,crc;};
#include "fw57.h"
static const uint8_t *fw57[4];
static int reserved57;
static int crcfile57(const uint8_t *p,unsigned n,unsigned expected){
 unsigned crc=~0u;for(unsigned i=0;i<n;i++){
  crc^=p[i];for(unsigned j=0;j<8;j++)crc=(crc>>1)^((crc&1)?0xedb88320u:0);
 }return ~crc==expected;
}
static int prepare57(const uint8_t *rd,unsigned size){
 if(!lk_dtb||!radio_map57||!memory57(radio_map57,radio_len57)||radio_conflict57||radio_nodes57!=7||gold_elapsed()>20){out("G57 STOP memory ownership\n");return 0;}
 for(unsigned i=0;i<4;i++){
  const struct blob57 *b=&blobs57[i];if(b->off>size||b->size>size-b->off||b->off%4096)return 0;
  fw57[i]=rd+b->off;
  if(!crcfile57(fw57[i],b->size,b->crc))return 0;
  if(i<3&&!gold55_layout(fw57[i],b->size,i))return 0;
  if(i==3&&(b->size!=688780||le57(fw57[i]+24)!=0xf0170011))return 0;
 }
 reserved57=1;out("G57 free mblock confirmed: EMI=b1000000 DMA=b2000000 firmware=4/4\n");plog_flush();return 1;
}
static int stage57(void){
 static const unsigned offsets[]={0,0x2a0000,0,0x170000},dates[]={0x88320,0x88310,0,0x88300};
 staged57=1;memset((void*)(uintptr_t)EMI57,0,0x500000);memset((void*)(uintptr_t)DMA57,0,0xb0000);
 for(unsigned i=0;i<4;i++)if(i!=2){
  unsigned n=blobs57[i].size-48;
  uint8_t *to=(uint8_t*)(uintptr_t)(EMI57+offsets[i]);
  memcpy(to,fw57[i]+48,n);sync54();if(memcmp_n(to,fw57[i]+48,n))return 0;
  memcpy((void*)(uintptr_t)(EMI57+dates[i]),fw57[i],15);
 }
 sync54();return 1;
}
static int radio57(void){
 if(!reserved57||!live55())return 0;
 unsigned old=rd32(G16_INF+0x380),peri=rd32(G16_INF+0x388),reset=rd32(C54_RST),cg=rd32(G16_INF+0x90);
 if(old!=0x8000||peri!=0x1000||reset!=0x1000||cg==~0u){out("G57 STOP inherited map or reset\n");return 0;}
 report58.stage=3;
 out("G57 staging ROM images\n");plog_flush();if(!stage57())return 0;
 int result=0;unsigned target=EMI57>>16;
 wr32(G16_INF+0x380,target);sync54();if(rd32(G16_INF+0x380)!=target)goto restore;
 wr32(0x180c1168u,rd32(0x180c1168u)|1);wr32(0x18002504u,0xf0170000);wr32(0x18002508u,0xf02a0000);
 for(unsigned k=0;k<4;k++){
  unsigned reg=0x180c1244u+8*k;wr32(reg,0x02080706);wr32(reg+4,rd32(reg+4)&~0x10000u);
 }
 wr32(0x180c1240u,(rd32(0x180c1240u)|0xf0f0u)&~0x100u);
 wr32(0x180c1130u,rd32(0x180c1130u)|0x100);wr32(0x18002440u,0x90000002);sync54();
 if(!live55()||rd32(0x18002504u)!=0xf0170000||rd32(0x18002508u)!=0xf02a0000||rd32(G16_INF+0x380)!=target)goto restore;
 out("G57 MCU release\n");plog_flush();wr32(C54_RST,0x88000000u);sync54();
 if(!poll54(C54_RST,C54_CPU,0))goto reset_mcu;
 unsigned idle=0;for(unsigned i=0;i<60;i++){idle=rd32(0x18002600);if(idle==0x1d1e)break;dbg_delay_ms(10);}
 g16_field("G57 MCU idle=",idle);out("\n");plog_flush();if(idle!=0x1d1e)goto reset_mcu;
 if(cg&0x80000000u){wr32(G16_INF+0x84,0x80000000u);sync54();}
 if(!poll54(G16_INF+0x90,0x80000000u,0))goto reset_mcu;
 report58.stage=4;
 if(init57())result=passive57(fw57[2],blobs57[2].size);
 if(result==1 && report58.layout==20 && valid58(&report58) && ack54(2) &&
    rd32(C54_PWR)==13 && rd32(G16_INF+0x380)==target && !(rd32(W57(0x4208))&15)){
    live59=59;return 2;
 }
reset_mcu:
 wr32(C54_RST,0x88000000u|reset);sync54();dbg_delay_us(500);
 if(!poll54(C54_RST,0xffffff,reset)||result<0)return -1;
 if(cg&0x80000000u){wr32(G16_INF+0x80,0x80000000u);sync54();if(!poll54(G16_INF+0x90,0x80000000u,0x80000000u))return -1;}
restore:
 if(!live55())return -1;
 wr32(G16_INF+0x380,old);sync54();if(rd32(G16_INF+0x380)!=old)return -1;
 out(result?"G57 passive scan complete; MCU stopped\n":"G57 scan incomplete; MCU held\n");plog_flush();return result;
}
