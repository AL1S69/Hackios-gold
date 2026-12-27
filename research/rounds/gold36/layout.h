/* GOLD SD deployment v1. All addresses below are 512-byte LBAs. */
#define GV_FIRST 41943040ull
#define GV_END 50331648ull
#define GV_LIMIT ((GV_END-GV_FIRST)*512ull)
#define GV_LABEL 55572480ull
static const char gv_label[]="GOLD-IOSDATA-v1\nA=41943040 B=46137344 SLOT=4194304 SYS=50331648 AUX=55574528\n";
static int gv_mbr(const uint8_t *p)
{
    static const uint8_t entries[66]={
        0,254,255,255,12,254,255,255,0,8,0,0,0,248,127,2,
        0,254,255,255,218,254,255,255,0,0,128,2,0,200,35,1,
        [64]=85,[65]=170};
    for(unsigned i=0;i<66;i++)if(p[446+i]!=entries[i])return 0;
    return 1;
}
static int gv_label_ok(const uint8_t *p)
{
    for(unsigned i=0;i<512;i++)if(p[i]!=(i<sizeof(gv_label)?(uint8_t)gv_label[i]:0))return 0;
    return 1;
}
static int gv_range(uint64_t off,uint64_t n)
{
    return ((off|n)&4095)==0 && off<GV_LIMIT && n && n<=GV_LIMIT-off &&
        off/(GV_LIMIT/2)==(off+n-1)/(GV_LIMIT/2);
}
