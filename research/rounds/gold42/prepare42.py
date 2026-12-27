from pathlib import Path
import difflib
W=Path(__file__).resolve().parent
for n in ('MiniIOMobileFramebuffer.cpp','real-redwood_audio.c','keys34.c','mtkloader.c','redwood_emmc.c','inject_sb.c'):
 s=old=(W/n).read_text()
 def sub(a,b):
  global s
  assert s.count(a)==1,a
  s=s.replace(a,b)
 if n=='MiniIOMobileFramebuffer.cpp':
  sub('static TUNABLE(uint32_t, gSwapInUse,','static TUNABLE(uint32_t, gMailbox42, "gold_mailbox", 0);\nstatic TUNABLE(uint32_t, gSwapInUse,')
  sub('unsigned        fSwapFirst, fSwapsWaiting;', '''unsigned        fSwapFirst, fSwapsWaiting;
    uint64_t queued42[SWAP_QUEUE];
    unsigned merged42,backlog42;
    uint64_t wait42,max42;''')
  sub('fSwapsWaiting++;','queued42[slot]=mach_absolute_time();\n    fSwapsWaiting++;')
  sub('void\nIOMobileFramebuffer::presenter(void)',(W/'queue42.h').read_text()+'\nvoid\nIOMobileFramebuffer::presenter(void)')
  sub('static uint8_t swap[SWAP_SIZE];         /* (one thread) */','''static uint8_t swap[SWAP_SIZE];         /* (one thread) */
    merged42=backlog42=0;wait42=max42=0;''')
  sub('memcpy(swap, fSwap[fSwapFirst], SWAP_SIZE);','''/* Only this thread consumes entries. Producers append, never mutate a queued entry.
         * Keep both surfaces pinned while checking fences outside fSwapLock. */
        if(fSwapsWaiting>1)backlog42++;
        if(gMailbox42==1 && gSwapInUse && !fFlip && !gGoldDirty && fWidth==750 && fHeight==1624 && fSwapsShown>5 && !__atomic_load_n(&goldBlank,__ATOMIC_SEQ_CST)){
            for(unsigned i=1;i<SWAP_QUEUE && fSwapsWaiting>1;i++){
                unsigned a=fSwapFirst,b=(a+1)%SWAP_QUEUE;
                MiniIOSurface *u=fSwapSurfaces[a][0],*v=fSwapSurfaces[b][0];
                if(!pair42(fSwap[a],u,fSwap[b],v))break;
                IOLockUnlock(fSwapLock);
                bool ready42=MiniIOSurfaceDrawn(u,0)&&MiniIOSurfaceDrawn(v,0);
                IOLockLock(fSwapLock);
                if(!ready42 || fSwapFirst!=a || fSwapsWaiting<2 || __atomic_load_n(&goldBlank,__ATOMIC_SEQ_CST))break;
                fSwapSurfaces[a][0]=NULL;fSwapFirst=b;fSwapsWaiting--;merged42++;
                IOLockWakeup(fSwapLock,&fSwapsWaiting,true);
                IOLockUnlock(fSwapLock);
                MiniIOSurfaceUse(u,-1);MiniIOSurfaceDrop(u);
                IOLockLock(fSwapLock);
            }
        }
        uint64_t dt42=mach_absolute_time()-queued42[fSwapFirst];wait42+=dt42;if(dt42>max42)max42=dt42;
        memcpy(swap, fSwap[fSwapFirst], SWAP_SIZE);''')
  sub('if(fStatFrames && (g34reports%3==0 || fStatLost))redwood_host_keep_add("G41 q frames=%u held=%u lost=%u beat=%u wait_us=%u",fStatFrames,fStatHeld,fStatLost,fStatOnBeat,fStatOnBeat?(unsigned)(beat/fStatOnBeat/1000):0u);','''if(fStatFrames && (g34reports%3==0 || fStatLost || merged42)){
            uint64_t sum=0,high=0;absolutetime_to_nanoseconds(wait42,&sum);absolutetime_to_nanoseconds(max42,&high);
            redwood_host_keep_add("G42 queue n=%u backlog=%u merged=%u held=%u lost=%u avg_us=%u max_us=%u",fStatFrames,backlog42,merged42,fStatHeld,fStatLost,(unsigned)(sum/fStatFrames/1000),(unsigned)(high/1000));
        }
        wait42=max42=0;merged42=backlog42=0;''')
  sub('if (fStatFrames && nanos && g34reports++<130)', 'if (fStatFrames && nanos && g34reports++<110)')
  sub('if(g34reports<100 && g38Short+g38Long+g38Slow>=100)','if(g34reports<100 && !(g34reports%2) && g38Short+g38Long+g38Slow>=100)')
 elif n=='keys34.c':
  sub('static void probe41(unsigned tick){','''static unsigned prevStatus42;
static void probe41(unsigned tick){''')
  sub('    if(dsi41 &&', '''    unsigned status42=both&0x600002;
    if(status42!=prevStatus42 || tick==24){
        redwood_host_keep_add("G42 domains wifi_bt=%u conn_ctl=%x audio=%u disp=%u mismatch=%x",(both>>1)&1,r41(spm41,0x304),(both>>22)&1,(both>>21)&1,(a^b)&0x600002);
        prevStatus42=status42;
    }
    if(dsi41 &&''')
  sub('unsigned nominal=mode && act==2400', 'unsigned nominal=mode && act==2400')
  sub('redwood_host_keep_add("G41 DSI mode=', '''unsigned confirm=r41(dsi41,0x28)&65535;
        if(confirm!=fp)nominal=0;
        redwood_host_keep_add("G42 N17 VFP=%u/%u table=%u target90=%s mode=%u",fp,confirm,nominal,nominal==90?"match":"unconfirmed",mode);
        redwood_host_keep_add("G41 DSI mode=''')
  sub('if(count==24 || count==2400 || count==9600 || count==24000 || count==48000)probe41(count);','if(count==24 || count==2400 || count==9600 || count==16000 || count==24000 || count==36000 || count==48000)probe41(count);')
 elif n=='real-redwood_audio.c':
  sub('static redwood_audio_sink_t audio_sink;', '''static redwood_audio_sink_t audio_sink;
/* Separate HAL delivery from hardware consumption. No PCM contents retained. */
struct gold42_pcm_stats {uint64_t offered,accepted,unrouted; unsigned peak_l,peak_r;};
static struct gold42_pcm_stats pcm42;
static void account42(struct gold42_pcm_stats *m,unsigned n,unsigned accepted,bool routed,unsigned l,unsigned r){
    m->offered+=n;
    if(!routed)m->unrouted+=n;
    else m->accepted+=accepted>n?n:accepted;
    if(l>m->peak_l)m->peak_l=l;
    if(r>m->peak_r)m->peak_r=r;
}''')
  sub('loudest = stretch_peak;', 'loudest = stretch_peak;\n    struct gold42_pcm_stats local42=pcm42;\n    bzero(&pcm42,sizeof(pcm42));')
  sub('static unsigned reports37;','''static unsigned reports37;
    if(sound && reports37<12)redwood_host_keep_add("G42 PCM offered=%llu accepted=%llu no_sink=%llu peaks=%u/%u",local42.offered,local42.accepted,local42.unrouted,local42.peak_l,local42.peak_r);''')
  sub('uint32_t loudest = 0, taken = 0;','uint32_t loudest = 0, taken = 0,peaks42[2]={0,0};')
  sub('if (level > loudest) {','if(level>peaks42[i&1])peaks42[i&1]=level;\n        if (level > loudest) {')
  sub('stretch_lost += count - taken;', 'stretch_lost += count - (taken>count?count:taken);')
  sub('stretch_last = mach_absolute_time();','account42(&pcm42,count,taken,audio_sink!=NULL,peaks42[0],peaks42[1]);\n    stretch_last = mach_absolute_time();')
 elif n=='mtkloader.c':
  s=s.replace('GOLD41','GOLD42');sub('out("OVL0 L0_CON ");','''out("G42 OVL base=");out_hex(OVL0_BASE);out(" addr=");out_hex(rd32(OVL0_BASE+OVL_L0_ADDR));
    out(" pitch=");out_hex(rd32(OVL0_BASE+OVL_L0_PITCH));out(" layers=");out_hex(rd32(OVL0_BASE+OVL_SRC_CON));
    out(" LK span=");out_hex(LK_FB_SIZE);out(" required2=");out_hex(2ULL*PANEL_H*fb_pitch);out(" flip disabled\\n");
    out("OVL0 L0_CON ");''')
 elif n=='redwood_emmc.c':
  sub('redwood_host_keep_add("G41 slot=%u lba=%llu header4k_blank=%u read-only",slot,lba,nz==0?1u:0u);','''const uint8_t *bytes42=(const uint8_t*)hdr36;
        unsigned signature42=((unsigned)bytes42[1024]<<8)|bytes42[1025];
        redwood_host_keep_add("G42 slot=%u lba=%llu blank4k=%u hfs=%u apfs=%u read-only",slot,lba,nz==0?1u:0u,signature42==0x482b?1u:signature42==0x4858?2u:0u,hdr36[8]==0x4253584e?1u:0u);''')
 elif n=='inject_sb.c':
  sub('gold_note("G41 locale=%s preferred=%s",locale,pref);','''gold_note("G41 locale=%s preferred=%s",locale,pref);
        for(unsigned t=0;t<80;t++){
            dispatch_after(dispatch_time(DISPATCH_TIME_NOW,(int64_t)t*2*NSEC_PER_SEC),dispatch_get_main_queue(), ^{
                Class screen=objc_getClass("UIScreen");SEL ms=sel_registerName("mainScreen"),br=sel_registerName("brightness");
                if(!screen || !class_getClassMethod(screen,ms) || !class_getInstanceMethod(screen,br))return;
                id display=((id(*)(id,SEL))objc_msgSend)((id)screen,ms);if(!display)return;
                double level=((double(*)(id,SEL))objc_msgSend)(display,br);if(!(level>=0 && level<=1))return;
                static int last42=-1;int pct=(int)(level*100+0.5);
                if(last42!=pct){last42=pct;gold_note("G42 brightness UI=%d%% panel_write=0",pct);}
            });
        }''')
 assert s!=old;Path(n.replace('real-','')).write_text(s);(W/(n+'.patch')).write_text(''.join(difflib.unified_diff(old.splitlines(True),s.splitlines(True))))
