/* MT6833 AXI PDMA. Adapted from redwood_mtkwifi.c, polled one-shot.
 * No join, TX data, stored SSID or software-created success. */
#define W57(x) (0x18000000u+(x))
#include "event58.h"
static unsigned echo58;
static unsigned idx57[5],seq57;
static const unsigned rings57[]={0x4300,0x43f0,0x4330,0x4400,0x4410};
static unsigned slot57(unsigned r,unsigned s){return DMA57+0x10000+(r*32+s)*4096;}
static unsigned desc57(unsigned r,unsigned s){return DMA57+0x4000+r*512+s*16;}
static void trace58(unsigned ring){
 unsigned base=W57(rings57[ring]);report58.seq=seq57;
 report58.txcpu=rd32(base+8);report58.txdma=rd32(base+12);
 report58.rx0=rd32(W57(0x440c));report58.rx1=rd32(W57(0x441c));
 report58.irq=rd32(W57(0x4200));report58.glo=rd32(W57(0x4208));
 g16_field("G58 PDMA stage=",report58.stage);g16_field(" reason=",report58.reason);g16_field(" seq=",seq57);
 g16_field(" ring=",ring);g16_field(" cpu=",report58.txcpu);g16_field(" dma=",report58.txdma);
 g16_field(" rx0=",report58.rx0);g16_field(" rx1=",report58.rx1);g16_field(" irq=",report58.irq);
 g16_field(" glo=",report58.glo);g16_field(" len=",report58.rxlen);g16_field(" event=",report58.event);
 g16_field(" rxd=",report58.layout);out("\n");plog_flush();
}
static int stop57(void){
 unsigned v=rd32(W57(0x4208));if(v==~0u)return 0;
 wr32(W57(0x4204),0);wr32(W57(0x4208),v&~5u);sync54();
 for(unsigned j=0;j<100;j++){if(!(rd32(W57(0x4208))&15))return 1;dbg_delay_us(1000);}return 0;
}
static int rings_init57(void){
 unsigned v=rd32(W57(0x4208));if(v==~0u||(v&15))return 0;
 wr32(W57(0x4204),0);wr32(W57(0x4224),0);wr32(W57(0x4160),rd32(W57(0x4160))|16);
 wr32(W57(0x420c),~0u);sync54();seq57=0;
 for(unsigned r=0;r<5;r++){
  for(unsigned i=0;i<32;i++){
   unsigned d=desc57(r,i);wr32(d,r<3?0:slot57(r,i));wr32(d+4,r<3?0x80000000u:3840u<<16);wr32(d+8,0);wr32(d+12,0);
  }
  idx57[r]=0;unsigned base=W57(rings57[r]);
  wr32(base,desc57(r,0));wr32(base+4,32);wr32(base+8,r<3?0:31);
  const unsigned ext[]={0x4500,0x4508,0x450c,0x4580,0x4584};wr32(W57(ext[r]),0);sync54();
  if(rd32(base)!=desc57(r,0)||rd32(base+4)!=32||rd32(base+12)!=0||rd32(W57(ext[r]))!=0)return 0;
 }
 /* MT6833 CONNAC PDMA, not Xaga WFDMA. Match asicPdmaConfig then
  * asicEnableFWDownload. Interrupts remain masked at the CPU. */
 wr32(W57(0x41f4),0x3c);wr32(W57(0x4204),0x20080093);
 wr32(W57(0x4208),(v&~0xff0u)|0x44001875u);wr32(W57(0x4224),0);sync54();
 unsigned cfg=rd32(W57(0x4208));if(cfg==~0u||(cfg&5)!=5)return 0;
 wr32(W57(0x4208),cfg|512u);sync54();return poll54(W57(0x4208),0x205,0x205);
}
static int send57(int init,unsigned cid,unsigned set,const void *p,unsigned len){
 unsigned r=init?2:1,s=idx57[r],d=desc57(r,s),next=(s+1)%32;
 if(len>2048||!(rd32(d+4)&0x80000000u)||gold_elapsed()>50)return 0;
 uint8_t *f=(uint8_t*)(uintptr_t)slot57(r,s);memset(f,0,64);
 unsigned n=len+64;f[0]=n;f[1]=n>>8;f[3]=cid?0x80:0xf8;f[5]=0xa0;f[7]=cid?2:3;
 f[32]=n-32;f[33]=(n-32)>>8;f[36]=cid;f[37]=0xa0;f[38]=set;f[39]=++seq57;if(!init)f[42]=3;
 if(len)memcpy(f+64,p,len);
 wr32(d,slot57(r,s));wr32(d+4,(n<<16)|(1u<<30));sync54();wr32(W57(rings57[r]+8),next);sync54();
 uint64_t end=until57(400);while(dbg_ticks()<end){if((rd32(W57(rings57[r]+12))&0xfff)==next){idx57[r]=next;return 1;}dbg_delay_us(20);}return 0;
}
static int receive57(unsigned r,uint8_t *f){
 unsigned s=idx57[r],d=desc57(r,s),flags=rd32(d+4);if(!(flags&0x80000000u))return 0;
 sync54();unsigned n=(flags>>16)&0x3fff;if(!n||n>3840||rd32(d)!=slot57(r,s))return -1;
 memcpy(f,(const void*)(uintptr_t)slot57(r,s),n);wr32(d+4,3840u<<16);sync54();wr32(W57(rings57[r]+8),s);idx57[r]=(s+1)%32;
 return (int)n;
}
static int event57(int init,unsigned eid,unsigned ms,uint8_t *body,unsigned cap){
 static uint8_t buf[3840];uint64_t end=until57(ms);unsigned hdr=init?8:12;
 while(dbg_ticks()<end && gold_elapsed()<55){
  for(unsigned r=3;r<5;r++){
   int n=receive57(r,buf);if(n<0){report58.reason=4;return -1;}if(n<16)continue;
   if(init){report58.rxlen=n;report58.event=n>=26?(unsigned)buf[20]|((unsigned)buf[21]<<8)|((unsigned)buf[24]<<16)|((unsigned)buf[25]<<24):0;}
   unsigned type=buf[2]+256u*buf[3];
   if(!init&&(type&0xe00f)!=0xe000){if(eid==13)beacon_layout59(buf,n,report58.layout);continue;}
   if(r!=4 && !init)continue;
   int offset=event_offset58(buf,(unsigned)n,eid,seq57,hdr,echo58,report58.layout);
   if(offset<0)continue;
   if(!report58.layout)report58.layout=(unsigned)offset;
   unsigned len=(unsigned)n-(unsigned)offset-hdr;const uint8_t *p=buf+offset+hdr;
   if(eid==13&&!done57(p,len,1))continue;
   if(len>cap)len=cap;
   memcpy(body,p,len);return (int)len;
  }
  dbg_delay_us(50);
 }return -1;
}
static int initcmd57(unsigned id,const unsigned *p,unsigned n){
 uint8_t status=255;
 if(!send57(1,id,0,p,n)){report58.reason=2;return 0;}
 if(event57(1,1,2000,&status,1)!=1){if(!report58.reason)report58.reason=3;return 0;}
 if(status){report58.reason=7;g16_field("G58 FW status=",status);out("\n");return 0;}return 1;
}
static int download57(const uint8_t *data,unsigned bytes){
 if(!gold55_layout(data,bytes,2))return 0;
 unsigned off=0;
 for(unsigned i=0;i<5;i++){
  const uint8_t *r=data+bytes-236+i*40;unsigned dest=le57(r+16),n=le57(r+20);
  if(r[24]&128){
   if(dest<0xf0000000u||n>0x500000||dest-0xf0000000u>0x500000-n)return 0;
   void *p=(void*)(uintptr_t)(EMI57+(dest-0xf0000000u));memcpy(p,data+off,n);sync54();if(memcmp_n(p,data+off,n))return 0;
  }else{
   unsigned config[]={dest,n,0x8000000f};if(!initcmd57(1,config,12))return 0;
   for(unsigned j=0;j<n;j+=2048)if(!send57(1,0,0,data+off+j,n-j<2048?n-j:2048))return 0;
  }
  off+=n;g16_field("G57 RAM region=",i);out(" OK\n");plog_flush();
 }
 unsigned start[]={1,0x73000};if(!initcmd57(2,start,8))return 0;
 for(unsigned i=0;i<500;i++){unsigned sync=rd32(W57(0xc1140));if(sync==~0u)return 0;if((sync&6)==6)return 1;dbg_delay_ms(10);}return 0;
}
static int passive57(const uint8_t *data,unsigned bytes){
 report58.stage=5;
 out("G57 driver own\n");plog_flush();
 for(int i=0;i<10;i++){
  wr32(W57(0x7000),2);sync54();if(poll54(W57(0x7000),1,0))break;dbg_delay_ms(195);
 }
 if(rd32(W57(0x7000))&1){report58.reason=1;return 0;}
 if(rd32(W57(0x4208))&15)return -1;
 int success=0;unsigned stage=1;
 unsigned irq=rd32(W57(0x7008));if(irq==~0u)return 0;
 wr32(W57(0x7008),1);sync54();
 if(!rings_init57()){report58.reason=1;goto stop;}
 report58.stage=6;trace58(2);
 stage=2;
 for(unsigned i=0;i<2;i++){
  unsigned q[]={0,0x80021000u+i*4,0};uint8_t answer[8];
  echo58=q[1];report58.rxlen=0;report58.event=0;
  if(!send57(1,3,0,q,12)){report58.reason=2;goto stop;}
  if(event57(1,2,1500,answer,8)!=8){if(!report58.reason)report58.reason=report58.rxlen?5:3;goto stop;}
  g16_field("G58 ROM reg=",echo58);g16_field(" value=",le57(answer+4));out("\n");
  if(le57(answer)!=echo58||!version58(i,le57(answer+4))){report58.reason=6;goto stop;}
  echo58=0;trace58(2);
 }
 report58.stage=7;stage=3;out("G57 PDMA ROM ACK\n");plog_flush();if(!download57(data,bytes))goto stop;
 report58.stage=8;stage=4;wr32(W57(0x4208),rd32(W57(0x4208))&~512u);sync54();
 static uint8_t cap[2048],scan[1188],junk[3840];uint8_t basic[12]={0},act[12]={0,1,0,0,2,0x47,0x4f,0x4c,0x44,0x57,1,0},done[16];
 if(!send57(0,0x8a,0,NULL,0)||event57(0,0xec,1500,cap,sizeof cap)<4)goto stop;
 stage=5;if(!send57(0,2,1,basic,12)||!send57(0,0x11,1,act,12))goto stop;
 for(unsigned r=3;r<5;r++)for(unsigned i=0;i<32;i++){int got=receive57(r,junk);if(got<0)goto stop;if(!got)break;}
 report58.stage=9;count57=0;request57(scan,1);stage=6;out("G57 SCAN_REQ_V2 passive 2.4GHz\n");plog_flush();
 if(!send57(0,3,1,scan,sizeof scan))goto stop;
 int done_len=event57(0,13,8500,done,sizeof done);if(done_len<5)goto stop;
 g16_field("G59 firmware beacons=",done_len>=12?le57(done+8):~0u);out("\n");
 for(unsigned i=0;i<32;i++){int n=receive57(3,junk);if(n<=0)break;beacon_layout59(junk,n,report58.layout);}
 out("G57 SCAN_DONE channels=");out_dec(done[4]);out(" unique_bss=");out_dec(count57);out("\n");
 for(unsigned i=0;i<count57&&i<12;i++){out("G57 BSS channel=");out_dec(hits57[i].ch);if(hits57[i].dbm!=-127){out(" signal=-");out_dec(-hits57[i].dbm);out("dBm");}out("\n");}
 report58.stage=10;report58.channels=done[4];report58.total=count57;
 for(unsigned i=0;i<14;i++)report58.strongest[i]=-127;
 for(unsigned i=0;i<count57;i++){
   unsigned k=hits57[i].ch-1;report58.counts[k]++;
   if(hits57[i].dbm>report58.strongest[k])report58.strongest[k]=hits57[i].dbm;
 }
 act[1]=0;success=send57(0,0x11,1,act,12);
stop:
 if(!success){out("G57 PDMA stopped stage=");out_dec(stage);out("\n");}plog_flush();
 if(!success&&!report58.reason)report58.reason=8;
 trace58(stage>=4?1:2);
 if(!stop57())return -1;
 wr32(W57(0x41f4),0);wr32(W57(0x7008),success?0:irq);sync54();
 memset(hits57,0,sizeof hits57);memset(junk,0,sizeof junk);return success;
}
