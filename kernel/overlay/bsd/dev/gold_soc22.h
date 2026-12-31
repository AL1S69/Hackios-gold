/* MT6833 soc2_2 E1 / 6631 only. Addresses below are MCU addresses,
 * not Linux physical addresses. Validate the entire plan before any DMA. */
static unsigned gold55_le32(const unsigned char *p){
    return p[0]|(unsigned)p[1]<<8|(unsigned)p[2]<<16|(unsigned)p[3]<<24;
}
static int gold55_layout(const unsigned char *p,unsigned n,unsigned part){
    if(!p || part>2)return 0;
    if(part<2){
        if(n!=(part?241508u:186544u))return 0;
        return gold55_le32(p+16)==0x53504c41u && gold55_le32(p+24)==(part?0xf02a0011u:0xf0000011u);
    }
    if(n!=739532 || p[n-36]!=14 || p[n-34]!=5)return 0;
    const unsigned dst[]={0x73000,0x2014400,0x40100000,0xf02f0000,0xf0386000};
    const unsigned sizes[]={0xdc0,0xc0,0x2660,0x87220,0x2a050};
    const unsigned flags[]={0x27,7,7,0x80,0x80};
    unsigned limit=n-36-5*40,at=0;
    for(unsigned i=0;i<5;i++){
        const unsigned char *r=p+limit+i*40;
        unsigned dest=gold55_le32(r+16),len=gold55_le32(r+20);
        if(dest!=dst[i]||len!=sizes[i]||len>limit-at||r[24]!=flags[i])return 0;
        if(i>=3 && (dest-0xf0000000u)>0x500000u-len)return 0;
        at+=len;
    }
    return limit-at==144; /* metadata is not a sixth download region */
}
