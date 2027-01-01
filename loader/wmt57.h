/* Mandatory STP over BTIF PIO, then sequenced WMT. No AP-DMA FIFO. */
#define BT57 0x1100c000u
static unsigned tx57,rx57,full57;
static uint64_t until57(unsigned ms){return dbg_ticks()+dbg_freq()*ms/1000;}
static unsigned crc57(const uint8_t *p,unsigned n){
 unsigned v=0;while(n--){v^=*p++;for(int k=0;k<8;k++)v=(v>>1)^((v&1)?0xa001:0);}return v;
}
static int put57(const uint8_t *p,unsigned n,uint64_t end){
 while(n){unsigned l=rd32(BT57+0x14);if(l==~0u||dbg_ticks()>=end)return 0;
  if(!(l&64)){dbg_delay_us(5);continue;}
  for(int i=0;i<16&&n;i++,n--)*(volatile uint8_t*)(uintptr_t)BT57=*p++;
 }sync54();return 1;
}
static int get57(uint64_t end){
 while(dbg_ticks()<end){unsigned l=rd32(BT57+0x14);if(l==~0u||(l&0x1e))return -1;
  if(l&1)return rd32(BT57)&255;
  dbg_delay_us(5);
 }return -1;
}
static int wmt57(const uint8_t *cmd,unsigned len,const uint8_t *expect,unsigned size){
 uint8_t frame[70];static uint8_t ans[2048];if(len>64||len<4)return 0;
 unsigned wak=rd32(BT57+0x64);if(wak==~0u)return 0;
 wr32(BT57+0x64,wak&~1u);dbg_delay_us(150);wr32(BT57+0x64,wak|1);dbg_delay_ms(20);
 frame[0]=0x80|(full57?((tx57<<3)|((rx57+7)&7)):0);frame[1]=64;frame[2]=len;
 frame[3]=full57?(uint8_t)(frame[0]+64+len):0;memcpy(frame+4,cmd,len);
 unsigned crc=full57?crc57(cmd,len):0;frame[4+len]=crc;frame[5+len]=crc>>8;
 uint64_t end=until57(cmd[1]==0x14?4000:1500);
 if(!put57(frame,len+6,end))return 0;
 if(full57)tx57=(tx57+1)&7;
 for(unsigned attempts=0;attempts<48;attempts++){
  int a=get57(end);if(a<0)return 0;if((a&0xc0)!=0x80)continue;
  int b=get57(end),c=get57(end),d=get57(end);if(b<0||c<0||d<0)return 0;
  unsigned n=((b&15)<<8)|c;if(!n)continue;
  if(n>sizeof(ans)||(full57&&((a+b+c)&255)!=d))return 0;
  for(unsigned i=0;i<n;i++){int x=get57(end);if(x<0)return 0;ans[i]=x;}
  int lo=get57(end),hi=get57(end);if(lo<0||hi<0)return 0;
  if(full57){if(crc57(ans,n)!=(unsigned)(lo+256*hi))return 0;
   int fresh=((unsigned)(a>>3)&7)==rx57;if(fresh)rx57=(rx57+1)&7;
   uint8_t ack[4]={0x80|((rx57+7)&7),0,0,0};ack[3]=ack[0];if(!put57(ack,4,end))return 0;if(!fresh)continue;
  }
  if(((b>>4)&7)!=4||n<5||ans[1]!=cmd[1])continue;
  return n>=size && !ans[4] && !memcmp_n(ans,expect,size);
 }return 0;
}
static int init57(void){
 tx57=rx57=full57=0;
 wr32(BT57+0xc,0);wr32(BT57+0x6c,rd32(BT57+0x6c)|1);wr32(BT57+0x60,0x18);
 wr32(BT57+8,2);wr32(BT57+8,0);wr32(BT57+8,4);wr32(BT57+8,0);wr32(BT57+0x4c,4);wr32(BT57+4,0);sync54();
 static const uint8_t query[]={1,4,1,0,4},initial[]={2,4,6,0,0,4,0x11,0,0,0},set[]={1,4,5,0,3,0xdb,14,0x68,1},setok[]={2,4,2,0,0,3},final[]={2,4,6,0,0,4,0xdb,14,0x68,1};
 static const uint8_t chip[]={1,2,5,0,0x11,0x33,0x68,0,0},ok[]={2,2,1,0,0},adie[]={1,2,1,0,0x12},adieok[]={2,2,5,0,0},tssi[]={1,2,4,0,16,3,0xc0,14},cal[]={1,20,1,0,1},calok[]={2,20};
 #define ASK57(x,y,n) do{if(!wmt57(x,sizeof(x),y,sizeof(y))){out("G57 WMT stop=" n "\n");return 0;}}while(0)
 ASK57(query,initial,"query");ASK57(set,setok,"set");full57=1;dbg_delay_ms(10);ASK57(query,final,"full");
 ASK57(chip,ok,"6833");ASK57(adie,adieok,"adie");ASK57(tssi,ok,"tssi");ASK57(cal,calok,"cal");
 #undef ASK57
 out("G57 WMT ready\n");plog_flush();return 1;
}
