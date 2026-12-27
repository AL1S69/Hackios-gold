/* G57 JM only. Reuse the empty md0 preload window BEFORE reading the SD.
 * L0..L3 map one 4K non-executable data page at VA 1MiB. No identity mode. */
#define J20_VA 0x100000u
#define J20_PA ((uint64_t)SYSTEM_PA)
#define J20_TARGET 512u
#define J20_SIG 0x47503230u
#ifndef J20_SIM
#define J20_MEM ((volatile uint64_t *)(uintptr_t)J20_PA)
#define J20_SYNC() __asm__ volatile("dsb sy" ::: "memory")
#endif
static uint64_t j20_entry(unsigned n)
{
    if(n==0 || n==512 || n==1024)return (J20_PA+(n/512+1)*4096ull)|0x403ull;
    if(n==1536+256)return (J20_PA+16384)|(1ull<<54)|0x443ull;
    return 2; /* kbase AArch64 invalid entry */
}
static int j20_tables(void)
{
    volatile uint64_t *pt=J20_MEM;
    volatile uint32_t *job=(volatile uint32_t *)(pt+2048);
    if((J20_PA&4095) || J20_PA>((1ull<<40)-20480))return 0;
    for(unsigned i=0;i<2048;i++)pt[i]=j20_entry(i);
    for(unsigned i=0;i<1024;i++)job[i]=0;
    job[4]=(1u<<16)|(2u<<1); /* v9: bit 0 reserved */
    job[8]=J20_VA+J20_TARGET*4;job[10]=6;job[12]=J20_SIG;
    job[J20_TARGET-1]=0x12345678;job[J20_TARGET]=~J20_SIG;job[J20_TARGET+1]=0xabcdef01;
    J20_SYNC();
    for(unsigned i=0;i<2048;i++)if(pt[i]!=j20_entry(i))return 0;
    return job[4]==0x10004 && job[6]==0 && job[7]==0 && job[8]==0x100800 && !job[9] && job[10]==6 && job[12]==J20_SIG && job[J20_TARGET]==~J20_SIG;
}
static uint32_t j20_r(unsigned off){return rd32(G16_GPU+off);}
static void j20_w(unsigned off,uint32_t v){g19_write(G16_GPU+off,v);}
static int j20_wait(unsigned off,uint32_t mask,uint32_t expected)
{
    for(unsigned i=0;i<10000;i++) {
        uint32_t v=j20_r(off);
        if(v!=~0u && (v&mask)==expected)return 1;
        dbg_delay_us(10);
    }
    g16_field("G20 timeout offset=",off);g16_field(" value=",j20_r(off));out("\n");plog_flush();return 0;
}
static int j20_slots_idle(void)
{
    for(unsigned i=0;i<3;i++) {
        unsigned base=0x1800+i*0x80;
        if(j20_r(base+0x60)!=0 || (j20_r(base+0x24)&0xff)!=0)return 0;
    }
    return 1;
}
static int j20_reset(void)
{
    j20_w(0x28,0);j20_w(0x24,0x100);
    if(j20_r(0x20)&0x100)return 0;
    j20_w(0x30,1);
    if(!j20_wait(0x20,0x100,0x100))return 0;
    j20_w(0x24,0x100);return j20_r(0)==0x90930010;
}
/* Never continue into XNU. A reset failure goes directly to board reset,
 * not a power cut on a potentially busy bus. */
static int j20_run(uint32_t way)
{
    volatile uint32_t *job=(volatile uint32_t *)(J20_MEM+2048);
    if(!g19_ready(way) || !g18_rail_ok() || !j20_slots_idle() || !j20_tables()) {
        out("G20 refused: prerequisites\n");return -1;
    }
    out("G20 soft reset\n");plog_flush();if(!j20_reset())return -1;
    int ok=0;
    out("G20 internal power\n");plog_flush();
    j20_w(0x190,1); /* Tiler powers first L2 on this JM. */
    if(!j20_wait(0x160,1,1)||!j20_wait(0x150,1,1))goto finish;
    j20_w(0x180,5);if(!j20_wait(0x140,5,5))goto finish;
    out("G20 L2 tiler shaders ready; AS0 four-level\n");plog_flush();
    j20_w(0x1008,0);j20_w(0x2008,0);j20_w(0x1004,0x20002);j20_w(0x2004,0x10001);
    if(!j20_wait(0x2428,1,0))goto finish;
    j20_w(0x2430,0x42000006);j20_w(0x2434,0);
    j20_w(0x2400,(uint32_t)J20_PA);j20_w(0x2404,(uint32_t)(J20_PA>>32));
    j20_w(0x2408,0x88);j20_w(0x240c,0);j20_w(0x2418,1);
    if(!j20_wait(0x2428,1,0) || (j20_r(0x2430)&15)!=6 || j20_r(0x2400)!=(uint32_t)J20_PA ||
       j20_r(0x2404)!=(uint32_t)(J20_PA>>32) || j20_r(0x2000) || j20_r(0x1000) ||
       j20_r(0x18e0) || !g19_ready(way)) {out("G20 AS or slot not ready\n");goto finish;}
    j20_w(0x18c0,J20_VA);j20_w(0x18c4,0);j20_w(0x18d0,5);j20_w(0x18d4,0);j20_w(0x18d8,0x83300);
    out("G20 JS1 WRITE_VALUE start\n");plog_flush();J20_SYNC();j20_w(0x18e0,1);
    for(unsigned i=0;i<10000;i++) {
        if((j20_r(0x1000)&0x20002)||j20_r(0x2000)||(j20_r(0x20)&0x81))break;
        dbg_delay_us(10);
    }
    J20_SYNC();
    ok=(j20_r(0x1000)&0x20002)==2 && !(j20_r(0x20)&0x81) && !j20_r(0x2000) &&
       !j20_r(0x241c) && job[J20_TARGET]==J20_SIG && job[J20_TARGET-1]==0x12345678 && job[J20_TARGET+1]==0xabcdef01;
    for(unsigned i=0;i<2048;i++)if(J20_MEM[i]!=j20_entry(i))ok=0;
finish:
    g16_field("G20 IRQ=",j20_r(0x1000));g16_field(" JS=",j20_r(0x18a4));g16_field(" GPU=",j20_r(0x20));
    g16_field(" MMU=",j20_r(0x2000));g16_field(" fault=",j20_r(0x241c));g16_field(" address=",j20_r(0x2420));
    g16_field(" descriptor=",job[0]);g16_field(" word=",job[J20_TARGET]);out("\n");
    out(ok?"G20 PASS isolated writeback\n":"G20 FAIL no verified writeback\n");plog_flush();
    if(!j20_reset() || !j20_slots_idle() || !j20_wait(0x140,5,0) ||
       !j20_wait(0x150,1,0) || !j20_wait(0x160,1,0))return -1;
    out("G20 reset complete; returning domains\n");plog_flush();return ok;
}
