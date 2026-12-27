from pathlib import Path
import difflib,sys
w=Path(sys.argv[1]); diff=''
for name in ['sd.h','mtkloader.c']:
 p=Path(name);old=s=p.read_text();assert old==(w/name).read_text()
 def sub(a,b):
  global s
  assert s.count(a)==1,a
  s=s.replace(a,b)
 if name=='sd.h':
  sub('static const char *sd_err;', '''static const char *sd_err;
static unsigned sd_burst;
/* Never widen an RXDATA MMIO access. Combine adjacent words only at the
 * naturally aligned DRAM destination (arm64 little endian, MMU off). */
static inline void sd_drain8(volatile uint32_t *outp)
{
    uint32_t a=sd_rd(MSDC_RXDATA), b=sd_rd(MSDC_RXDATA);
    uint32_t c=sd_rd(MSDC_RXDATA), d=sd_rd(MSDC_RXDATA);
    uint32_t e=sd_rd(MSDC_RXDATA), f=sd_rd(MSDC_RXDATA);
    uint32_t g=sd_rd(MSDC_RXDATA), h=sd_rd(MSDC_RXDATA);
    volatile uint64_t *q=(volatile uint64_t *)(uintptr_t)outp;
    q[0]=a|((uint64_t)b<<32); q[1]=c|((uint64_t)d<<32);
    q[2]=e|((uint64_t)f<<32); q[3]=g|((uint64_t)h<<32);
}''')
  sub('for (unsigned i=0; i<words; i++) *dest++ = sd_rd(MSDC_RXDATA);','''if (sd_burst && words==32 && !((uintptr_t)dest&7)) {
                sd_drain8(dest); sd_drain8(dest+8); sd_drain8(dest+16); sd_drain8(dest+24);
                dest+=32;
            } else {
                for (unsigned i=0; i<words; i++) *dest++ = sd_rd(MSDC_RXDATA);
            }''')
 else:
  sub('static uint64_t load_system_from_sd(void)', '#include "fast.h"\nstatic uint64_t load_system_from_sd(void)')
  sub('t0 = dbg_ticks();\n\twhile (done < SD_SYS_BYTES)',r'''t0 = dbg_ticks();
    int selected=wide?sd_tune():0;
    unsigned profile=selected>0?(unsigned)selected:0;
    if(selected<0) {
        profile=1; /* restart in standard 4-bit first */
        if(!sd_recover(&wide,&profile))return 0;
    }
    out("SDF selected=");out_dec(profile);out("\n");plog_flush();
    while (done < SD_SYS_BYTES)''')
  sub('uint32_t blocks = SD_READ_BLOCKS;', 'uint32_t blocks = profiles[profile].blocks;')
  sub('if (!sd_read(SD_SYS_LBA + done / 512, blocks,\n\t\t    (void *)(uintptr_t)(SYSTEM_PA + done))) {\n\t\t\tif (wide && gold_elapsed() < 840 && gold_narrow()) {\n\t\t\t\twide = 0;', '''if (!sd_bulk(SD_SYS_LBA + done / 512, blocks,
            (void *)(uintptr_t)(SYSTEM_PA + done),profile)) {
            if (sd_recover(&wide,&profile)) {''')
  sub('out("GOLD19b bad SD APFS header\\n"); return 0;', 'if (sd_recover(&wide,&profile)) continue;\n            out("GOLD19b bad SD APFS header\\n"); return 0;')
  sub('out_dec((uint32_t)(el * 1000 / dbg_freq()));\n\t\tout(" ms\\n");\n\t}\n\treturn done;','''out_dec((uint32_t)(el * 1000 / dbg_freq()));
        out(" ms incl tuning; SDF final=");out_dec(profile);out(" KiB/s=");out_dec(el?(done/1024)*dbg_freq()/el:0);out("\\n");
    }
    return done;''')
  sub('out("GOLD19b SD->RAM:', 'out("GOLD19b-SDF SD->RAM:')
 p.write_text(s);diff+=''.join(difflib.unified_diff(old.splitlines(True),s.splitlines(True),name,name))
(w/'fast.patch').write_text(diff)
