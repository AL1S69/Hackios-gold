/* MT6833 PWRAP_CAP_ARB, MT6359P. No PMIC register writes. Only the
 * read command and acknowledge of our own completion touch the wrapper. */
#define G17_WRAP 0x10026000u
#define G17_CMD (G17_WRAP+0x880)
#define G17_DATA (G17_WRAP+0x894)
#define G17_ACK (G17_WRAP+0x8a4)
#define G17_STA (G17_WRAP+0x8a8)
static int g17_wait(unsigned want)
{
    uint32_t s=0;
    for (unsigned i=0;i<1000;i++) {
        s=rd32(G17_STA);
        if (s==~0u) break;
        if (((s>>1)&7)==want) return 1;
        dbg_delay_us(1);
    }
    g16_field("G17 PWRAP timeout sta=",s);g16_field(" expected=",want);out("\n");return 0;
}
static int g17_read(uint32_t reg,uint16_t *value)
{
    switch(reg) {
    case 0x1be2: case 0x1bf4: case 0x1f98: case 0x1c2e: case 0x1c32: case 0x1be6: case 0x1c0c: case 0x1c20: break;
    case 0x2a: case 0x592: case 0x594: case 0x596: case 0x108e: break;
    case 0x040e: case 0x0008: case 0x000a:
    case 0x1708: case 0x1726: case 0x1728: case 0x172e:
    case 0x1f2e: case 0x1f32: case 0x1f36: case 0x1b4a: break;
    default: return 0;
    }
    if(!g17_wait(0)) return 0;
    wr32(G17_CMD,reg); /* ARB read: unshifted address and no write bit */
    if(!g17_wait(6)) return 0;
    *value=(uint16_t)rd32(G17_DATA);
    wr32(G17_ACK,1);
    return g17_wait(0);
}
struct g17_rails { uint16_t ctl[2],mon[2],sel[2],da[2]; };
static int g17_sample(struct g17_rails *r)
{
    return g17_read(0x1708,&r->ctl[0]) && g17_read(0x1728,&r->mon[0]) &&
        g17_read(0x172e,&r->sel[0]) && g17_read(0x1726,&r->da[0]) &&
        g17_read(0x1f2e,&r->ctl[1]) && g17_read(0x1f32,&r->mon[1]) &&
        g17_read(0x1b4a,&r->sel[1]) && g17_read(0x1f36,&r->da[1]);
}
static unsigned g17_uv(unsigned i,uint16_t da)
{
    return (i?500000u:400000u)+((da>>(i?8:0))&127u)*6250u;
}
static int g17_probe(const char *phase)
{
    uint16_t test=0,hw=0,sw=0; struct g17_rails a,b;
    out("G17 PWRAP read-only ");out(phase);out("\n");plog_flush();
    if (!g17_read(0x40e,&test) || test!=0x5aa5) {
        g16_field("G17 skip DEW_READ_TEST=",test);out("\n");return 0;
    }
    if (!g17_read(8,&hw)||!g17_read(10,&sw)) return 0;
    g16_field("G17 DEW OK hw=",hw);g16_field(" sw=",sw);out("\n");
    if (!hw || hw==0xffff || !sw || sw==0xffff || !g17_sample(&a)) return 0;
    dbg_delay_us(250);
    if (!g17_sample(&b) || !g17_read(0x40e,&test) || test!=0x5aa5) return 0;
    unsigned mask=0;
    for(unsigned i=0;i<2;i++) {
        out(i?"G17 vsram_md":"G17 vproc1");
        g16_field(" ctl=",b.ctl[i]);g16_field(" mon=",b.mon[i]);g16_field(" sel=",b.sel[i]);g16_field(" da=",b.da[i]);
        if (a.ctl[i]!=b.ctl[i]||a.mon[i]!=b.mon[i]||a.sel[i]!=b.sel[i]||a.da[i]!=b.da[i]) mask|=4;
        if (b.ctl[i]==0xffff || b.mon[i]==0xffff || b.sel[i]==0xffff || b.da[i]==0xffff) mask|=8;
        if ((b.ctl[i]&b.mon[i]&1)==0) {mask|=1u<<i;out(" not confirmed ON\n");}
        else {out(" selector_uV=");out_dec(g17_uv(i,b.da[i]));out("\n");}
    }
    unsigned v=g17_uv(0,b.da[0]),vs=g17_uv(1,b.da[1]);
    if (!mask && (v<575000 || v>850000 || vs<750000 || vs>850000 || vs<v || vs-v>200000)) mask|=16;
    g16_field("G17 supply flags=",mask);out(" no rail changes; softpipe\n");plog_flush();
    return 1; /* completed a sample, not permission to power up */
}
