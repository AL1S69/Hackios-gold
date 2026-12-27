/* v9 JM: four single-tile color clears. No executable mappings or panel DMA.
 * VA 100000 descriptors; 101000..102fff: 32x32 linear RGBA8 + guards.
 * Prepare the entire frame before AS0 update. No CPU drawing after submit. */
#define F21_BASE (J20_VA+0x1800u)
#define F21_SENTINEL 0x5a17715au
static const uint32_t f21_colors[4]={0xff0000ff,0xff00ff00,0xffff0000,0xffffffff};
static void f21_prepare(volatile uint32_t *p)
{
    /* sample_locations: sample 0 and origin at (128,128). */
    p[0xc00/4]=p[0xc00/4+32]=0x00800080;
    for(unsigned i=1024;i<3072;i++)p[i]=F21_SENTINEL;
    for(unsigned t=0;t<4;t++) {
        unsigned off=0x100+t*0x100;
        volatile uint32_t *j=p+off/4,*fb=j+16,*rt=fb+32;
        j[4]=0x10012; /* index 1, FRAGMENT=9; one tile at (0,0) */
        j[10]=(J20_VA+off+64)|1; /* MFBD tag, single attachment */
        fb[4]=J20_VA+0xc00;fb[8]=fb[10]=0x000f000f;
        fb[11]=(1u<<24)|(1u<<15)|(8u<<9)|(2u<<6); /* 1 KiB TIB, 256 px */
        fb[12]=1u<<16; /* default D24, no depth surface */
        rt[0]=1u<<26; /* RGBA8 internal */
        rt[1]=(1u<<31)|(0x688u<<16)|(2u<<8)|(19u<<3)|1u; /* clean write, XYZW, linear */
        rt[8]=F21_BASE+(t&1)*64+(t>>1)*2048;rt[10]=128;
        for(unsigned i=12;i<16;i++)rt[i]=f21_colors[t];
    }
}
static int f21_verify(volatile uint32_t *p,unsigned done)
{
    for(unsigned i=0;i<2048;i++)if(J20_MEM[i]!=j20_entry(i))return 0;
    for(unsigned i=1024;i<3072;i++) {
        uint32_t expected=F21_SENTINEL;
        if(i>=1536 && i<2560){unsigned k=i-1536,t=(k/512)*2+(k%32)/16;if(t<done)expected=f21_colors[t];}
        if(p[i]!=expected){g16_field("G21 bad index=",i);g16_field(" expected=",expected);g16_field(" got=",p[i]);out("\n");return 0;}
    }
    return p[J20_TARGET]==J20_SIG && p[J20_TARGET-1]==0x12345678 && p[J20_TARGET+1]==0xabcdef01;
}
static int f21_render(uint32_t way,volatile uint32_t *p)
{
    j20_w(0x1004,2);
    if(!f21_verify(p,0))return 0;
    for(unsigned t=0;t<4;t++){
        unsigned off=0x100+t*0x100;
        volatile uint32_t *j=p+off/4;
        if(!g19_ready(way)||!g18_rail_ok()||!j20_slots_idle()||j20_r(0x1000)||j20_r(0x2000)||
           (j20_r(0x20)&0x81)||j[0]||j[4]!=0x10012||j[6]||j[7]||j[10]!=J20_VA+off+65||j[11])return 0;
        g16_field("G21 JS0 tile=",t);out("\n");plog_flush();
        j20_w(0x1840,J20_VA+off);j20_w(0x1844,0);j20_w(0x1850,5);j20_w(0x1854,0);j20_w(0x1858,0x83300);
        J20_SYNC();j20_w(0x1860,1);
        for(unsigned k=0;k<10000;k++){
            if(j20_r(0x1000)||j20_r(0x2000)||(j20_r(0x20)&0x81))break;
            dbg_delay_us(10);
        }
        J20_SYNC();uint32_t irq=j20_r(0x1000);
        g16_field("G21 IRQ=",irq);g16_field(" JS0=",j20_r(0x1824));g16_field(" desc=",j[0]);
        g16_field(" MMU=",j20_r(0x2000));g16_field(" fault=",j20_r(0x241c));g16_field(" address=",j20_r(0x2420));
        g16_field(" pixel=",p[1536+(t&1)*16+(t>>1)*512]);out("\n");plog_flush();
        if(irq!=1 || j[0]!=1 || j20_r(0x2000) || j20_r(0x241c) || (j20_r(0x20)&0x81) || !f21_verify(p,t+1))return 0;
        j20_w(0x1004,1);
    }
    return 1;
}
