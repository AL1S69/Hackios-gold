/* SD read-only tuning. Both scratch ranges are overwritten by md0 preload. */
#define FAST_BYTES (1024u*1024u)
struct sd_profile { unsigned blocks, burst; };
static const struct sd_profile profiles[]={{256,0},{2048,0},{2048,1},{512,1}};
#define PROFILE_N (sizeof(profiles)/sizeof(profiles[0]))
static int sd_bulk(uint64_t lba,unsigned blocks,void *dst,unsigned profile)
{
    if(profile>=PROFILE_N || !blocks || blocks>profiles[profile].blocks || lba<SD_SYS_LBA ||
       lba>SD_SYS_LBA+SD_SYS_BYTES/512 || blocks>SD_SYS_LBA+SD_SYS_BYTES/512-lba)return 0;
    sd_burst=profiles[profile].burst;
    int ok=sd_read(lba,blocks,dst);
    sd_burst=0;
    return ok;
}
static int sd_trial(unsigned index,uint64_t lba,uint8_t *buf,uint64_t *time)
{
    unsigned n=profiles[index].blocks;
    uint64_t start=dbg_ticks();
    for(unsigned at=0;at<FAST_BYTES/512;at+=n) {
        if(!sd_bulk(lba+at,n,buf+at*512,index))return 0;
    }
    *time=dbg_ticks()-start;
    return *time!=0;
}
static int sd_tune(void)
{
    uint8_t *base=(uint8_t *)(uintptr_t)SYSTEM_PA,*trial=base+FAST_BYTES;
    uint64_t total[PROFILE_N]={0};unsigned wins[PROFILE_N]={0},best=0;
    for(unsigned pass=0;pass<2;pass++) {
        uint64_t lba=SD_SYS_LBA+(pass?(SD_SYS_BYTES/512-FAST_BYTES/512):0);
        uint64_t ref=0;
        if(!sd_trial(0,lba,base,&ref))return -1;
        total[0]+=ref;
        for(unsigned i=1;i<PROFILE_N;i++) {
            uint64_t t=0;
            if(!sd_trial(i,lba,trial,&t))return -1;
            for(unsigned k=0;k<FAST_BYTES/8;k++) {
                if(((volatile uint64_t *)base)[k]!=((volatile uint64_t *)trial)[k]) {
                    out("SDF mismatch profile=");out_dec(i);out("\n");return -1;
                }
            }
            total[i]+=t;
            if(t<ref)wins[i]++;
        }
    }
    for(unsigned i=0;i<PROFILE_N;i++) {
        out("SDF profile=");out_dec(i);out(" blocks=");out_dec(profiles[i].blocks);
        out(" burst=");out_dec(profiles[i].burst);out(" 2MiB us=");out_dec(total[i]*1000000/dbg_freq());out("\n");
        if(wins[i]==2 && total[i]*100<total[0]*97 && total[i]<total[best])best=i;
    }
    return (int)best;
}
static int sd_recover(int *wide,unsigned *profile)
{
    if(!*wide || gold_elapsed()>=840)return 0;
    int try_wide=(*profile!=0);
    *profile=0;*wide=0;
    if(!gold_narrow())return 0;
    if(try_wide) {
        if(gold_wide())*wide=1;
        else if(!gold_narrow())return 0;
    }
    out(*wide?"SDF retry standard 4-bit\n":"SDF retry standard 1-bit\n");
    return 1;
}
