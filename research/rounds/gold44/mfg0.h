/* GOLD18 gold/MT6833. Only MFG0_PWR_CON may be changed. No SPM unlock,
 * PMIC writes, bus protection changes, GPU register reads, or GPU jobs.
 * Order: gpufreq_mt6833.c __gpufreq_mfg0_control, bounded waits. */
#define G18_CON (G16_SPM + 0x308u)
#define G18_ACK (G16_SPM + 0x16cu)
#define G18_ACK2 (G16_SPM + 0x170u)
#define G18_OFF 0x1112u
#define G18_ON 0x0du
#define G18_WRITABLE 0x11fu
static void g18_log(const char *stage)
{
    out("G18 "); out(stage);
    g16_field(" con0=",rd32(G18_CON)); g16_field(" ack=",rd32(G18_ACK));
    g16_field(" ack2=",rd32(G18_ACK2));out("\n");plog_flush();
}
static int g18_rail_ok(void)
{
    struct g17_rails r;
    uint16_t hw,sw,t;
    if (!g17_read(0x40e,&t)||t!=0x5aa5||!g17_read(8,&hw)||hw!=0x5930||
        !g17_read(10,&sw)||sw!=0x5920||!g17_sample(&r)) return 0;
    return r.ctl[0]==1 && r.ctl[1]==1 && r.mon[0]==0x43 && r.mon[1]==3 &&
        r.sel[0]==0x48 && r.sel[1]==0x38 && r.da[0]==0x6c48 && r.da[1]==0x3824;
}
static int g18_ack(unsigned expected)
{
    uint32_t a=rd32(G18_ACK),b=rd32(G18_ACK2);
    return a!=~0u && b!=~0u && (a&0x3c)==expected && (b&0x3c)==expected;
}
static int g18_wait(unsigned expected,uint32_t con)
{
    for(unsigned i=0;i<500;i++) {
        if (g18_ack(expected) && rd32(G18_CON)==con) return 1;
        dbg_delay_us(10);
    }
    return 0;
}
static int g18_change(unsigned bit,int enable)
{
    uint32_t v=rd32(G18_CON);
    if ((v & ~(G18_WRITABLE|0x1000u)) || !(bit&G18_WRITABLE) || (bit&(bit-1))) return 0;
    uint32_t next=enable?v|bit:v&~bit;
    if (v!=next) {
        wr32(G18_CON,next);
#ifndef G18_MOCK
        __asm__ volatile("dsb sy" ::: "memory");
#endif
    }
    return (rd32(G18_CON)&G18_WRITABLE)==(next&G18_WRITABLE);
}
static int g18_off(void)
{
    uint32_t v=rd32(G18_CON);
    if (v==G18_OFF && g18_ack(0)) return 1;
    if ((v & ~(G18_WRITABLE|0x1000u))!=0) return 0;
    /* Do not cut power with SRAM still live. An interrupted power-on
     * can also leave the island isolated with both SRAM bits set. */
    if ((v&0x1100)!=0x1100) {
        if (!g18_ack(4) || !g18_change(0x100,1) || !g18_wait(4,0x110d)) return 0;
    }
    return g18_change(2,1) && g18_change(16,1) && g18_change(1,0) &&
        g18_change(4,0) && g18_change(8,0) && g18_wait(0,G18_OFF);
}
static int g18_baseline(const struct g16_state *s)
{
    if (!g18_ack(0) || s->ack==~0u || s->ack2==~0u || ((s->ack|s->ack2)&0x3c)) return 0;
    for(unsigned i=0;i<4;i++) if (s->con[i]!=G18_OFF) return 0;
    return (s->prot[0]&0x600000)==0 && (s->prot[1]&0x200000)==0 &&
        s->prot[2]!=~0u && (s->prot[2]&0xe0)==0xe0 && s->mux==0x1070000 &&
        s->pll==0x3f1 && s->pcw==0x20f0000 && s->power==0x80000001;
}
/* -1: stop and reset; 0: skip or failed but restored; 1: cycle complete */
static int g18_cycle(void)
{
    struct g16_state before,after;
    g18_log("preflight");
    g16_field("G18 protection enable=",rd32(G16_INF+0x220));
    g16_field(" bank1=",rd32(G16_INF+0x250));g16_field(" bank2=",rd32(G16_INF+0x710));
    out("\n");plog_flush();
    g16_take(&before);
    if (!g18_baseline(&before) || !g18_rail_ok()) {out("G18 skip baseline or supply\n");return 0;}
    dbg_delay_us(250);
    g16_take(&before);
    if (!g18_baseline(&before)||!g18_rail_ok()) {out("G18 skip unstable\n");return 0;}
    g18_log("request MFG0 only");
    int ok=g18_change(4,1) && g18_change(8,1) && g18_wait(4,0x111e);
    if (ok) {
        dbg_delay_us(100);
        g18_log("dual ACK");
        ok=g18_ack(4) && g18_change(16,0) && g18_change(2,0) &&
            g18_change(1,1) && g18_change(0x100,0) && g18_wait(4,G18_ON);
    }
    g18_log(ok?"SRAM ready":"transition failed");
    if (!g18_off()) {g18_log("rollback failed RESET");return -1;}
    dbg_delay_us(100);
    g16_take(&after);
    if (!g18_baseline(&after) || !g18_rail_ok()) {g18_log("postcheck failed RESET");return -1;}
    g18_log(ok?"PASS MFG0 restored":"FAIL MFG0 restored");return ok;
}
