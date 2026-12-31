#include "logic.h"
#include "ui.h"
/* LK atag,boot is a little-endian tag, not an FDT cell. Pass special boots
 * (including recovery on A/B devices) straight to the Android kernel. */
static int special48(const uint8_t *f){
 if(!f || dt_be32(f)!=FDT_MAGIC)return 1;
 unsigned size=dt_be32(f+4),st=dt_be32(f+8),names=dt_be32(f+12),ns=dt_be32(f+32),len=dt_be32(f+36);
 if(size<40 || size>0x800000 || st>size || names>size || ns>size-names || len>size-st)return 1;
 unsigned end=st+len;int depth=0,chosen=0;
 while(end-st>=4){unsigned t=dt_be32(f+st);st+=4;
  if(t==FDT_BEGIN_NODE){unsigned start=st;while(st<end && f[st])st++;if(st>=end)return 1;
   if(++depth==2)chosen=dt_streq((const char*)f+start,"chosen");st=(st+4)&~3u;
  }else if(t==FDT_END_NODE){if(--depth<0)return 1;}
  else if(t==FDT_PROP){if(end-st<8)return 1;unsigned n=dt_be32(f+st),k=dt_be32(f+st+4);st+=8;
   if(n>end-st || k>=ns)return 1;
   if(depth==2 && chosen && ns-k>=10 && dt_streq((const char*)f+names+k,"atag,boot")){
    if(n<12)return 1;
    return dt_be32(f+st+8)!=0;
   }
   st+=(n+3)&~3u;
  }else if(t==FDT_END)return 0;else if(t!=FDT_NOP)return 1;
  if(st>end)return 1;
 }return 1;
}
static int rtc48(void){
 uint16_t s,h,m,t;
 for(int j=0;j<2;j++){
  if(!g17_read(0x592,&s)||!g17_read(0x594,&m)||!g17_read(0x596,&h)||!g17_read(0x592,&t))return -1;
  if(s==t)return shanghai48(h&31,m&63,s&63);
 }return -1;
}
static int temp48(void){
 /* MT6359P AUXADC_RQST0: one-shot channel 3 only; no rail/clock writes. */
 if(!g17_wait(0))return 999;
 wr32(G17_WRAP+0x884,8);wr32(G17_CMD,(1u<<29)|0x1108u);dbg_delay_us(1600);
 for(int j=0;j<20;j++){uint16_t v;
  if(!g17_read(0x108e,&v))return 999;
  if(v&0x8000)return ntc48(v&4095);dbg_delay_us(100);
 }return 999;
}
static int buttons48(void){
 uint16_t top;if(!g17_read(0x2a,&top)||top==65535)return -1;
 unsigned k=*(volatile uint16_t*)0x10010004ULL;
 return ((top&8)?0:1)|((k&1)?0:2)|((top&2)?0:4);
}
static int boot_choice(void){
 if(special48((const uint8_t*)lk_dtb))return 0;
 if(rd32(OVL0_BASE+OVL_L0_ADDR)!=LK_FB_BASE || (rd32(OVL0_BASE+OVL_L0_PITCH)&65535)!=LK_FB_PITCH || !(rd32(OVL0_BASE+OVL_SRC_CON)&1))return 0;
 uint16_t test,id;
 int pm=g17_read(0x40e,&test)&&test==0x5aa5&&g17_read(8,&id)&&id==0x5930;
 base48(0);int shown=-1,lasttemp=999,selection=-1;uint64_t hz=dbg_freq(),start=dbg_ticks(),next=start;
 struct menu48 menu={start,0,0,0,0};
 for(;;){
  int prior=menu.sel,key=pm?buttons48():-1;uint64_t now=dbg_ticks();
  selection=step48(&menu,key,now,hz);if(selection>=0)break;
  if(prior!=menu.sel){card48(prior,0);card48(menu.sel,1);}
  int left=60-(int)((now-menu.last)/hz);
  if(left!=shown){shown=left;timer48(left);}
  if(now>=next){unsigned elapsed=(unsigned)((now-start)/hz);next=start+(elapsed+1ULL)*hz;
   if(!(elapsed%5))lasttemp=pm?temp48():999;
   clock48(pm?rtc48():-1,lasttemp);
  }
  dbg_delay_ms(10);
 }
 /* Manual confirmation and timeout share the same visible handoff. */
 dismiss51();__asm__ volatile("dsb sy" ::: "memory");
 menu_quiet51=quiet53(selection); /* iOS resumes the pre-G51 framebuffer console. */
 if(selection==1 || selection==2){
  /* Match Gold syscon-reboot-mode and the vendor WDT warm restart. */
  unsigned old=rd32(TOPRGU_BASE+0x24),v=mode48(old,selection);
  if(old!=~0u){
   marker_set(0);wr32(TOPRGU_BASE+0x24,v);__asm__ volatile("dsb sy":::"memory");
   if(rd32(TOPRGU_BASE+0x24)==v)wdt_reset();
   unsigned cur=rd32(TOPRGU_BASE+0x24);if(cur!=~0u)wr32(TOPRGU_BASE+0x24,(cur&~15u)|(old&15));
  }
  art48((1080-fail.w)/2,1160,&fail,ICE,0xff000000u);dbg_delay_ms(1200);
  dismiss51();__asm__ volatile("dsb sy" ::: "memory");return 0;
 }
 if(selection==3){
  /* Keep power held for one second to skip all experimental radio writes. */
  uint64_t since=dbg_ticks();
  while(buttons48()==4 && dbg_ticks()-since<hz)dbg_delay_ms(10);
  skip_wifi56=(dbg_ticks()-since>=hz);
  gold_start=dbg_ticks();return 1;
 }
 return 0;
}
