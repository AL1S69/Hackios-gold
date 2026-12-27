/* MT6833 identification only. Do not hand powered islands to the old XNU driver.
 * MT6833 gpufreq v2 self-controlled MTCMOS sequence. No PLL or rail writes. */
#define G19_WAY 0x1021504cu
static void g19_write(uint32_t a,uint32_t x)
{
    wr32(a,x);
#ifndef G19_MOCK
    __asm__ volatile("dsb sy" ::: "memory");
#endif
}
static int g19_wait(uint32_t a,uint32_t mask,uint32_t want)
{
    for(unsigned i=0;i<500;i++) {
        uint32_t v=rd32(a);
        if(v!=~0u && (v&mask)==want) return 1;
        dbg_delay_us(10);
    }
    g16_field("G19 timeout addr=",a);g16_field(" last=",rd32(a));out("\n");return 0;
}
static int g19_ack(unsigned mask)
{
    for(unsigned i=0;i<500;i++) { if(g18_ack(mask))return 1;dbg_delay_us(10); }
    return 0;
}
static int g19_bit(unsigned i,unsigned bit,int set)
{
    if(i>=4 || !bit || (bit&(bit-1)) || !(bit&G18_WRITABLE))return 0;
    uint32_t a=G18_CON+4*i,v=rd32(a);
    if(v&~0x111fu)return 0;
    uint32_t n=set?v|bit:v&~bit;
    if(v!=n)g19_write(a,n);
    return (rd32(a)&G18_WRITABLE)==(n&G18_WRITABLE);
}
static unsigned g19_mask(unsigned count){return ((1u<<count)-1u)<<2;}
static int g19_up(unsigned i)
{
    out("G19 starting MFG");out_dec(i);out("\n");plog_flush();
    if (!g18_ack(g19_mask(i)) || rd32(G18_CON+4*i)!=G18_OFF ||
        !g19_bit(i,4,1)||!g19_bit(i,8,1)||!g19_ack(g19_mask(i+1)))return 0;
    dbg_delay_us(100);
    int ready=g18_ack(g19_mask(i+1)) && g19_bit(i,16,0)&&g19_bit(i,2,0)&&g19_bit(i,1,1)&&g19_bit(i,256,0)&&
        g19_wait(G18_CON+4*i,~0u,G18_ON);
    g16_field("G19b PWR_CON=",rd32(G18_CON+4*i));g16_field(" ACK=",rd32(G18_ACK));g16_field(" ACK2=",rd32(G18_ACK2));out("\n");plog_flush();
    return ready;
}
static int g19_down(unsigned i)
{
    if(!g18_ack(g19_mask(i+1)) || !g19_bit(i,256,1) || !g19_wait(G18_CON+4*i,0x1100,0x1100))return 0;
    return g19_bit(i,2,1)&&g19_bit(i,16,1)&&g19_bit(i,1,0)&&g19_bit(i,4,0)&&g19_bit(i,8,0)&&
        g19_ack(g19_mask(i)) && rd32(G18_CON+4*i)==G18_OFF;
}
/* Only bit 11 is toggled. Bit 12 must stay set. Bit 0 was observed
 * on GOLD19 and has no documented GPU function. Preserve and recheck it;
 * reject every other unrecognised bit. */
static int g19_way_known(uint32_t v)
{
    return (v & 0x1000u) && !(v & ~0x1801u);
}
static int g19_bus(int on, uint32_t initial)
{
    /* Never clear unrelated bits or attempt a transition after state drift. */
    uint32_t way=rd32(G19_WAY);
    if(!g19_way_known(way) || ((way^initial)&~0x800u))return 0;
    uint32_t target=on?(way|0x800u):(way&~0x800u);
    if(way!=target)g19_write(G19_WAY,target);
    if(!g19_wait(G19_WAY,~0u,target))return 0;
    g16_field(on?"G19b WAY on=":"G19b WAY off=",rd32(G19_WAY));out("\n");plog_flush();
    static const uint16_t set[]={0x2a8,0x714,0x2a0,0x714},sta[]={0x258,0x724,0x228,0x724};
    static const uint32_t bits[]={0x200000,0x60,0x600000,0x80};
    for(unsigned k=0;k<4;k++) {
        unsigned i=on?(k+2)%4:k;
        g19_write(G16_INF+set[i]+(on?4:0),bits[i]);
        if(!on && !g19_wait(G16_INF+sta[i],bits[i],bits[i]))return 0;
    }
    if(on)for(unsigned i=0;i<4;i++)if(!g19_wait(G16_INF+sta[i],bits[i],0))return 0;
    return 1;
}
static int g19_ready(uint32_t initial)
{
    struct g16_state s;g16_take(&s);
    return !g16_blocked(&s) && s.pcw==0x20f0000 && s.mux==0x1070000 && rd32(G19_WAY)==(initial|0x800u);
}
#include "job20.h"
/* A negative result requires a warm reset, never XNU entry. */
static int g19_probe(void)
{
    struct g16_state s;g16_take(&s);
    if(!g18_baseline(&s)||!g18_rail_ok()) {out("G19 skip baseline\n");return 0;}
    uint32_t way=rd32(G19_WAY);g16_field("G19 WAY=",way);out("\n");plog_flush();
    if(!g19_way_known(way)){out("G19 skip unknown WAY\n");return 0;}
    dbg_delay_us(250);g16_take(&s);
    if(!g18_baseline(&s)||!g18_rail_ok()||rd32(G19_WAY)!=way)return 0;
    if(!g19_up(0)){g18_log("MFG0 failed");return g18_off()?0:-1;}
    if(!g19_up(1)){out("G19 MFG1 incomplete; reset\n");return -1;}
    out("G19 MFG1 ready, check interconnect\n");plog_flush();
    int identified=0;
    if(g19_bus(1,way)) {
        if(!g19_up(2)||!g19_up(3)){out("G19 shader power incomplete; reset\n");return -1;}
        if(g19_ready(way) && g18_rail_ok() && g19_ready(way)) {
            out("G19 domains ready; BG3D check\n");plog_flush();
            uint32_t cg=rd32(G16_CFG);g16_field("G19b BG3D=",cg);out("\n");plog_flush();
            if(cg==~0u)return -1;
            if(cg&1)g19_write(G16_CFG+8,1);
            if(g19_wait(G16_CFG,1,0) && g19_ready(way)) {
                out("G19 read GPU_ID\n");plog_flush();
                uint32_t id=rd32(G16_GPU);g16_field("G19 GPU_ID=",id);
                if((id>>16)==0x9093 && rd32(G16_GPU)==id) {
                    uint32_t sh=rd32(G16_GPU+0x100),tiler=rd32(G16_GPU+0x110),l2=rd32(G16_GPU+0x120);
                    uint32_t as=rd32(G16_GPU+0x18),js=rd32(G16_GPU+0x1c),mmu=rd32(G16_GPU+0x14);
                    g16_field(" shader=",sh);g16_field(" tiler=",tiler);g16_field(" L2=",l2);
                    g16_field(" AS=",as);g16_field(" JS=",js);g16_field(" MMU=",mmu);
                    identified=sh==5 && (tiler&1) && (l2&1) && (as&1) && (js&3)==3 && mmu!=~0u && mmu;
                }
                out("\n");plog_flush();
                if (identified && id==0x90930010 && rd32(G16_GPU+0x14)==0x2830 &&
                    rd32(G16_GPU+0x18)==0xff && rd32(G16_GPU+0x1c)==7 &&
                    rd32(G16_GPU+0x110)==1 && rd32(G16_GPU+0x120)==1 &&
                    !rd32(G16_GPU+0x104) && !rd32(G16_GPU+0x114) && !rd32(G16_GPU+0x124)) {
                    if(j20_run(way)<0){out("G20 stop: no confirmed quiescence; reset\n");plog_flush();return -1;}
                } else out("G20 skip: capability mismatch\n");
            }
            if(cg&1){g19_write(G16_CFG+4,1);if(!g19_wait(G16_CFG,1,1))return -1;}
        }
        if(!g19_down(3)||!g19_down(2))return -1;
    }
    if(!g19_bus(0,way)||!g19_down(1)||!g19_down(0))return -1;
    out(identified?"G19 G57 identified; domains off\n":"G19 not identified; domains off\n");plog_flush();
    /* Manufacturer shutdown asserts protection bits that may differ from LK.
     * Never clear them under an unpowered island just to match LK. */
    g16_take(&s);for(unsigned i=0;i<3;i++)g16_field(" G19 post-prot=",s.prot[i]);out("\n");
    g16_field("G19b final WAY=",rd32(G19_WAY));out("\n");plog_flush();
    /* Do not reopen a disabled path while the islands are off. */
    if(!g18_baseline(&s)||rd32(G19_WAY)!=way||!g18_rail_ok())return -1;
    return identified;
}
