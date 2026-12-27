/* MT6833 only. Exercise the two SPM power request bits while leaving isolation,
 * SRAM, clocks, reset and bus protection intact. Never access a gated device. */
static int ack44(unsigned mask,int want){
 for(unsigned i=0;i<200;i++){
  uint32_t a=rd32(G16_SPM+0x16c),b=rd32(G16_SPM+0x170);
  if(a==~0u||b==~0u)return 0;
  if((a&mask)==(want?mask:0u)&&(b&mask)==(want?mask:0u))return 1;
  dbg_delay_us(10);
 }
 return 0;
}
static int protected44(int audio){
 uint32_t a=rd32(G16_INF+0x228),b=rd32(G16_INF+0x258),c=rd32(G16_INF+0x724);
 if(a==~0u||b==~0u||c==~0u)return 0;
 return audio ? (c&0x10)==0x10 : ((a&0x46000)==0x46000 && (b&0x400)!=0);
}
static void wr44(uint32_t addr,uint32_t val){wr32(addr,val);
#ifndef MOCK44
 __asm__ volatile("dsb sy" ::: "memory");
#endif
}
static int domain44(int audio){
 const uint32_t addr=G16_SPM+(audio?0x358u:0x304u),mask=audio?(1u<<22):2u,off=audio?0x1112u:0x12u;
 uint32_t clk=rd32(G16_TOP+0x80),bus=rd32(G16_TOP+0x90);
 if(!protected44(audio)||rd32(addr)!=off||!ack44(mask,0))return 0;
 if(audio && ((clk&0x80000000u)||(bus&0x80u)))return 0;
 wr44(addr,off|4u);
 int ok=0;
 if(rd32(addr)==(off|4u)){
  wr44(addr,off|12u);
  ok=ack44(mask,1) && rd32(addr)==(off|12u) && protected44(audio);
  if(ok)dbg_delay_us(100);
 }
 /* Only undo our requests. A changed isolation bit or unknown state requires reset. */
 uint32_t cur=rd32(addr);
 if((cur&~12u)!=off)return -1;
 if(cur&4)wr44(addr,cur&~4u);
 if((rd32(addr)&~8u)!=off)return -1;
 if(rd32(addr)&8)wr44(addr,off);
 if(!ack44(mask,0)||rd32(addr)!=off||!protected44(audio))return -1;
 return ok?1:2;
}
static int board44(void){
 out("G44 guards");g16_field(" prot0=",rd32(G16_INF+0x228));g16_field(" prot1=",rd32(G16_INF+0x258));g16_field(" prot2=",rd32(G16_INF+0x724));g16_field(" audioclk=",rd32(G16_TOP+0x80));g16_field(" busclk=",rd32(G16_TOP+0x90));out("\n");plog_flush();
 for(int audio=0;audio<=1;audio++){
   int status=domain44(audio);
   out(audio?"G44 AUDIO isolated ":"G44 CONN isolated ");out(status<0?"rollback failed":status==1?"ACK and restore OK":status==2?"no ACK, restored":"skip prerequisites");out("\n");plog_flush();
   if(status<0)return 0;
 }
 return 1;
}
