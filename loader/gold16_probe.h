/* gold MT6833: read-only before XNU. No power-up or job submission.
 * Addresses: gold-fdt.dts /gpufreq and /mali@13000000; offsets and masks:
 * gpufreq_mt6833.h, scpsys.h, clk-mt6833.c, mali_kbase_gpu_regmap*.h.
 * Bits in the result indicate failed prerequisites, not device error codes. */
#define G16_SPM 0x10006000u
#define G16_INF 0x10001000u
#define G16_TOP 0x10000000u
#define G16_PLL 0x1000c000u
#define G16_CFG 0x13fbf000u
#define G16_GPU 0x13000000u
struct g16_state { uint32_t ack, ack2, con[4], prot[3], mux, pll, pcw, power; };
static void g16_take(struct g16_state *v)
{
    v->ack=rd32(G16_SPM+0x16c); v->ack2=rd32(G16_SPM+0x170);
    for (unsigned i=0;i<4;i++) v->con[i]=rd32(G16_SPM+0x308+4*i);
    v->prot[0]=rd32(G16_INF+0x228); v->prot[1]=rd32(G16_INF+0x258); v->prot[2]=rd32(G16_INF+0x724);
    v->mux=rd32(G16_TOP+0x50); v->pll=rd32(G16_PLL+0x268);
    v->pcw=rd32(G16_PLL+0x26c); v->power=rd32(G16_PLL+0x274);
}
static unsigned g16_blocked(const struct g16_state *v)
{
    unsigned reason=0;
    if (v->ack==~0u || v->ack2==~0u || (v->ack&v->ack2&0x3c)!=0x3c) reason|=1;
    for (unsigned i=0;i<4;i++) if ((v->con[i]&0x111fu)!=0xdu) reason|=2;
    if ((v->prot[0]&0x600000u)||(v->prot[1]&0x200000u)||(v->prot[2]&0xe0u)) reason|=4;
    if ((v->mux&0x840000u)!=0x40000u) reason|=8;
    if (!(v->pll&1) || v->pll==~0u || (v->power&3)!=1 || !(v->pcw&0x3fffffu) || v->pcw==~0u) reason|=16;
    return reason;
}
static void g16_field(const char *s,uint32_t x){out(s);out_hex(x);}
static void g16_probe(const char *phase)
{
    struct g16_state a,b;
    out("G16 GPU read-only ");out(phase);out("\n");plog_flush();
    g16_take(&a);
    g16_field("G16 ack=",a.ack);g16_field(" ack2=",a.ack2);
    for(unsigned i=0;i<4;i++) g16_field(" con=",a.con[i]);
    out("\nG16");for(unsigned i=0;i<3;i++) g16_field(" prot=",a.prot[i]);
    g16_field(" mux=",a.mux);g16_field(" pll=",a.pll);g16_field(" pcw=",a.pcw);g16_field(" power=",a.power);out("\n");
    g16_take(&b);
    unsigned reason=g16_blocked(&a)|g16_blocked(&b);
    if (a.pcw!=b.pcw || a.mux!=b.mux) reason|=32;
    if (reason) {g16_field("G16 SKIP GPU mask=",reason);out(" softpipe\n");plog_flush();return;}
    out("G16 check BG3D\n");plog_flush();
    uint32_t gate=rd32(G16_CFG);
    g16_field("G16 BG3D=",gate);out("\n");
    if (gate&1) {out("G16 SKIP gated\n");plog_flush();return;}
    out("G16 read GPU_ID\n");plog_flush();
    g16_take(&b);
    if (g16_blocked(&b) || (rd32(G16_CFG)&1)) {out("G16 SKIP state changed\n");return;}
    uint32_t id=rd32(G16_GPU);
    g16_field("G16 GPU_ID=",id);
    if (id!=rd32(G16_GPU) || (id>>28)!=9) {out(" unstable or unexpected architecture\n");plog_flush();return;}
    g16_field(" AS=",rd32(G16_GPU+0x18));g16_field(" JS=",rd32(G16_GPU+0x1c));
    g16_field(" shader=",rd32(G16_GPU+0x100));g16_field(" tiler=",rd32(G16_GPU+0x110));
    g16_field(" L2=",rd32(G16_GPU+0x120));out(" softpipe retained\n");plog_flush();
}
