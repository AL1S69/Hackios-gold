from pathlib import Path
import difflib
W=Path(__file__).resolve().parent
for n in ['keys34.c','redwood_emmc.c','MiniIOMobileFramebuffer.cpp','mtkloader.c','live-inject.c','inject_sb.c']:
 old=s=(W/n).read_text()
 def sub(a,b):
  global s
  assert s.count(a)==1,a
  s=s.replace(a,b)
 if n=='keys34.c':
  sub('reg!=0x59e)', 'reg!=0x59e && reg!=0x230c && reg!=0x2388 && reg!=0x2508 && reg!=0x2588 && reg!=0x2594 && reg!=0xd8a && reg!=0x1088)')
  sub('static unsigned keylines;', 'static unsigned keylines;\n'+(W/'probes41.h').read_text().replace('static unsigned level41;',''))
  sub('static bool pulse37;', 'static bool pulse37;\nstatic unsigned hits41,cool41;')
  sub('if(on)delay(20000);','if(on)delay(20000);')
  sub('redwood_host_keep_add("G39 VIBR sel=%x on=%u off=%u",sel,on?1u:0u,off?1u:0u);', '''hits41++;cool41=50;
    pulse37=on && off && hits41<12;
    redwood_host_keep_add("G41 VIBR id=%u sel=%x on=%u off=%u",hits41,sel,on?1u:0u,off?1u:0u);''')
  sub('if(pulse37 && button==REDWOOD_BUTTON_VOLUME_DOWN && pressed)vibr37();','if(pulse37 && !cool41 && (button==REDWOOD_BUTTON_VOLUME_DOWN || button==REDWOOD_BUTTON_VOLUME_UP) && pressed)vibr37();')
  sub('    int use_rtc=0;', '    if(pm)setup41();\n    int use_rtc=0;')
  sub('        IOSleep(12);','        IOSleep(12);\n        if(cool41)cool41--;')
  sub('        count++;','        if(count==24 || count==2400 || count==9600 || count==24000 || count==48000)probe41(count);\n        count++;')
  sub('gold35_capacity(-1,0);redwood_host_keep_add("G34 PMIC polling stopped");','pulse37=false;gold35_capacity(-1,0);redwood_host_keep_add("G34 PMIC polling stopped");')
 elif n=='redwood_emmc.c':
  sub('lck_mtx_lock(&sd_lock);\n    if (!sd_card_ready)', '''uint64_t begin41=mach_absolute_time();
    lck_mtx_lock(&sd_lock);
    uint64_t locked41=mach_absolute_time();
    if (!sd_card_ready)''')
  sub('sd_reads++;sd_total_blocks+=done/512;', '''sd_reads++;sd_total_blocks+=done/512;
    static uint64_t sum41,max41,wait41,slow41;
    uint64_t dur41=0,lock41=0;
    absolutetime_to_nanoseconds(mach_absolute_time()-locked41,&dur41);
    absolutetime_to_nanoseconds(locked41-begin41,&lock41);
    sum41+=dur41;wait41+=lock41;if(dur41>max41)max41=dur41;if(dur41>=11000000)slow41++;
    if(!(sd_reads%4096) || error){
        redwood_host_keep_add("G41 sd reads=%llu io_ms=%llu lock_ms=%llu max_us=%llu over11=%llu err=%d",sd_reads,sum41/1000000ull,wait41/1000000ull,max41/1000ull,slow41,error);
        sum41=max41=wait41=slow41=0;
    }''')
  sub('if(!sd_read_blocks(lba,1,hdr36)){','if(!sd_read_blocks(lba,8,hdr36)){')
  sub('for(unsigned j=0;j<128;j++)nz|=hdr36[j];','for(unsigned j=0;j<1024;j++)nz|=hdr36[j];')
  sub('G38 slot=%u lba=%llu blank=%u read-only','G41 slot=%u lba=%llu header4k_blank=%u read-only')
 elif n=='MiniIOMobileFramebuffer.cpp':
  sub('static unsigned g34reports;', '''static unsigned g34reports;
        if(fStatFrames && (g34reports%3==0 || fStatLost))redwood_host_keep_add("G41 q frames=%u held=%u lost=%u beat=%u wait_us=%u",fStatFrames,fStatHeld,fStatLost,fStatOnBeat,fStatOnBeat?(unsigned)(beat/fStatOnBeat/1000):0u);''')
  sub('g34reports++<150','g34reports++<130')
  sub('if (filter) {\n\t\t\tint64_t at = sample_at(y', '''if (filter) {
            if(cx1<=cx0 || cx0<0 || (uint32_t)cx1>fPanelWidth)continue;
            int64_t at = sample_at(y''')
  sub('if (px1 <= px0 || py1 <= py0) {','if (px1 <= px0 || py1 <= py0 || px1<=0 || px0>=(int32_t)fPanelWidth || py1<=0 || py0>=(int32_t)fPanelHeight) {')
  sub('for (uint32_t c = first; c <= last; c++) {\n\t\t\t\t\tuint32_t a = upper[c], b = lower[c];', '''uint32_t c=first;
                for(;c<last;c+=2){
                    uint32_t a=upper[c],b=lower[c],a1=upper[c+1],b1=lower[c+1];
                    if(a==b && a1==b1){mixed[c]=a;mixed[c+1]=a1;}
                    else {mixed[c]=blend(a,b,weight);mixed[c+1]=blend(a1,b1,weight);}
                }
                if(c==last){
                    uint32_t a = upper[c], b = lower[c];''')
 elif n=='mtkloader.c':
  s=s.replace('GOLD40','GOLD41');sub('memcpy(ba->commandLine, XNU_BOOT_ARGS, sizeof(XNU_BOOT_ARGS));','_Static_assert(sizeof(XNU_BOOT_ARGS)<=sizeof(ba->commandLine),"boot argument overflow");\n    memcpy(ba->commandLine, XNU_BOOT_ARGS, sizeof(XNU_BOOT_ARGS));')
 elif n=='live-inject.c':
  for a,b in [('1.0/60.0','1.0/90.0'),('"CA_HEARTBEAT_RATE","60"','"CA_HEARTBEAT_RATE","90"'),('0p0166667','0p0111111'),('G34 target=60','G35 target=90'),(' gold_hz=60 ',' gold_hz=90 ')]:sub(a,b)
  sub('gold_note("G32 desktop mode=%u gate=%u",g32,gate);','''gold_note("G32 desktop mode=%u gate=%u",g32,gate);
        uint64_t mem41=0;size_t len41=sizeof(mem41);
        if(!sysctlbyname("hw.memsize",&mem41,&len41,NULL,0))gold_note("G41 XNU managed MiB=%llu",(unsigned long long)(mem41>>20));''')
  sub('if (__atomic_fetch_add(&count,1,__ATOMIC_RELAXED)<32)', 'if (__atomic_fetch_add(&count,1,__ATOMIC_RELAXED)<8)')
  sub('gold_note("queue read type=%u button=%u service=%d",t.type,t.finger,buttons!=NULL);','{static unsigned logged41;if(logged41++<6)gold_note("queue read type=%u button=%u service=%d",t.type,t.finger,buttons!=NULL);}')
 else:
  sub('if (strstr(line,"hang") || strstr(line,"wallpaper:"))','if (strstr(line,"hang") || strstr(line,"wallpaper:"))')
  sub('gold_note("SpringBoard entered");','''gold_note("SpringBoard entered");
    dispatch_after(dispatch_time(DISPATCH_TIME_NOW,20*NSEC_PER_SEC),dispatch_get_main_queue(), ^{
        CFArrayRef langs=CFLocaleCopyPreferredLanguages();
        CFLocaleRef loc=CFLocaleCopyCurrent();char pref[32]={0},locale[48]={0};
        if(langs && CFArrayGetCount(langs))CFStringGetCString((CFStringRef)CFArrayGetValueAtIndex(langs,0),pref,sizeof(pref),kCFStringEncodingUTF8);
        if(loc)CFStringGetCString(CFLocaleGetIdentifier(loc),locale,sizeof(locale),kCFStringEncodingUTF8);
        gold_note("G41 locale=%s preferred=%s",locale,pref);
        if(langs)CFRelease(langs);if(loc)CFRelease(loc);
    });''')
 if n in ('live-inject.c','inject_sb.c'):
  a=s.index('\tuintptr_t pc = 0',s.index('say_the_fault(int signal_number'));b=s.index('\tsignal(signal_number, SIG_DFL);',a)
  s=s[:a]+'''    /* Keep a compact record before terminating; never walk an invalid frame pointer. */
    uintptr_t pc=0,lr=0;
    if(context && context->uc_mcontext){pc=context->uc_mcontext->__ss.__pc;lr=context->uc_mcontext->__ss.__lr;}
    char line[144]="G41 FAULT '''+('bb' if n=='live-inject.c' else 'sb')+''' sig/pc/lr/address ";
    uintptr_t values[4]={(uintptr_t)signal_number,pc>=slide?pc-slide:pc,lr>=slide?lr-slide:lr,info?(uintptr_t)info->si_addr:0};
    unsigned used=0;while(line[used])used++;
    for(unsigned j=0;j<4;j++){for(int shift=60;shift>=0;shift-=4)line[used++]="0123456789abcdef"[(values[j]>>shift)&15];line[used++]=' ';}
    if(sysctlbyname("kern.redwood.host_keep",NULL,NULL,line,used))write(2,line,used);
'''+s[b:]
 assert s!=old;Path(n).write_text(s);(W/(n+'.patch')).write_text(''.join(difflib.unified_diff(old.splitlines(True),s.splitlines(True))))
