from pathlib import Path
import difflib
W=Path(__file__).resolve().parent
for n in ['keys34.c','mtkloader.c','redwood_emmc.c','MiniIOMobileFramebuffer.cpp']:
 old=s=(W/n).read_text()
 def sub(a,b):
  global s
  assert s.count(a)==1,a
  s=s.replace(a,b)
 if n=='keys34.c':
  sub('reg!=0x1d56)', 'reg!=0x1d56 && reg!=0x592 && reg!=0x594 && reg!=0x596 && reg!=0x598 && reg!=0x59c && reg!=0x59e)')
  sub('static void keythread34', (W/'rtc38.h').read_text()+'\nstatic void keythread34')
  sub('    int requested=0;', '    int use_rtc=0;\n    if(pm && PE_parse_boot_argn("gold_rtc",&use_rtc,sizeof(use_rtc)) && use_rtc==1)setclock38();\n    int requested=0;')
  sub('    pulse37=pm && PE_parse_boot_argn("gold_vib",&requested,sizeof(requested)) && requested==1 &&\n        sample_pmic(0x1fae,&sel) && sample_pmic(0x1d52,&en);\n    redwood_host_keep_add("G37 VIBR sel=%x en=%x probe=%u",sel,en,pulse37?1u:0u);', '''    /* gold_vib=0: no motor access, 1: inspect only, 2: one guarded key pulse. */
    pulse37=false;
    if(pm && PE_parse_boot_argn("gold_vib",&requested,sizeof(requested)) && (requested==1 || requested==2)){
        unsigned mon=0;
        bool ok=sample_pmic(0x1fae,&sel) && sample_pmic(0x1d52,&en) && sample_pmic(0x1d56,&mon);
        pulse37=ok && requested==2 && ((sel>>8)&15)==11 && en==0 && mon!=65535 && !(mon&1);
        redwood_host_keep_add("G38 VIBR level=%d read=%u sel=%x en=%x mon=%x armed=%u",requested,ok?1u:0u,sel,en,mon,pulse37?1u:0u);
    }''')
  sub('int on=0;thread_t th;', '''int on=0,board=0;thread_t th;
    if(!PE_parse_boot_argn("gold_board",&board,sizeof(board)) || board!=6833)return;''')
  sub('gw=ml_io_map(0x10026000,0x1000);gk=ml_io_map(0x10010000,0x1000);', '''unsigned wrap=0,keypad=0;
    if(!PE_parse_boot_argn("gold_wrap",&wrap,sizeof(wrap)) || !PE_parse_boot_argn("gold_kpd",&keypad,sizeof(keypad)) ||
       wrap!=0x10026000 || keypad!=0x10010000){redwood_host_keep_add("G38 board resources rejected");return;}
    gw=ml_io_map(wrap,0x1000);gk=ml_io_map(keypad,0x1000);''')
 elif n=='mtkloader.c':s=s.replace('GOLD37','GOLD38')
 elif n=='redwood_emmc.c':
  sub('sd_card_ready=true;\n    printf("G36 sd0:', '''/* Check only the two existing archive header sectors, before publishing sd0.
     * No SD writes. Never interpret an unknown header as permission to initialize it. */
    int slots38=0;
    if(PE_parse_boot_argn("gold_slots",&slots38,sizeof(slots38)) && slots38==1)for(unsigned slot=0;slot<2;slot++){
        uint64_t lba=GV_FIRST+(GV_END-GV_FIRST)/2*slot;
        if(!sd_read_blocks(lba,1,hdr36)){
            redwood_host_keep_add("G38 slot %u unavailable",slot);
            if(!sd_identify() || !gold36_valid())return ENXIO;
            break;
        }
        unsigned nz=0;for(unsigned j=0;j<128;j++)nz|=hdr36[j];
        redwood_host_keep_add("G38 slot=%u lba=%llu blank=%u read-only",slot,lba,nz==0?1u:0u);
    }
    sd_card_ready=true;
    printf("G36 sd0:''')
 elif n=='MiniIOMobileFramebuffer.cpp':
  sub('uint32_t        fStatFrames;', 'uint32_t        fStatFrames;\n    uint32_t g38Short, g38Long, g38Slow, g38Idle;')
  sub('nanos /= NSEC_PER_MSEC;\n\t\tif (nanos >= FRAME_PAUSE)', '''if(nanos<17500000)g38Short++;else if(nanos<34000000)g38Long++;else if(nanos<100000000)g38Slow++;else g38Idle++;
        nanos /= NSEC_PER_MSEC;
        if (nanos >= FRAME_PAUSE)''')
  sub('fStatFrames = 0;', '''if(g34reports<100 && g38Short+g38Long+g38Slow>=100)
            redwood_host_keep_add("G38 frame gaps <17.5=%u <34=%u <100=%u idle=%u",g38Short,g38Long,g38Slow,g38Idle);
        g38Short=g38Long=g38Slow=g38Idle=0;
        fStatFrames = 0;''')
 assert old!=s;Path(n).write_text(s);(W/(n+'.patch')).write_text(''.join(difflib.unified_diff(old.splitlines(True),s.splitlines(True))))
PY=None
