from pathlib import Path
import difflib
W=Path(__file__).resolve().parent
for n in ['keys34.c','redwood_backlight.c','MiniIOMobileFramebuffer.cpp','redwood_audio.c','mtkloader.c']:
 old=s=(W/n).read_text()
 def sub(a,b):
  global s
  assert s.count(a)==1,a
  s=s.replace(a,b)
 if n=='keys34.c':
  sub('No PMIC register writes.', 'Only VIBR enable is touched if the inherited voltage is correct.')
  sub('reg!=0xe0a)', 'reg!=0xe0a && reg!=0x1d52 && reg!=0x1fae && reg!=0x1d56)')
  sub('static unsigned keylines;', '''static unsigned keylines;
/* Exactly one bounded, optional tactile test per boot on first volume-down.
 * MT6359P: no selector, clock, reset, or charger writes. Only this thread owns PMIF. */
static bool pulse37;
static bool set37(unsigned val){
    if(!wait_wrap(0))return false;
    wrap_cmd(0x884,val&65535);wrap_cmd(0x880,(1u<<29)|0x1d52u);
    delay(50);return wait_wrap(0);
}
static void vibr37(void){
    unsigned sel=0,old=0,mon=0,check=0;
    pulse37=false;
    if(!sample_pmic(0x1fae,&sel)||!sample_pmic(0x1d52,&old)||!sample_pmic(0x1d56,&mon)||
       ((sel>>8)&15)!=11 || old!=0 || mon==65535 || (mon&1)){
        redwood_host_keep_add("G37 VIBR skip sel=%x en=%x mon=%x",sel,old,mon);return;
    }
    bool on=set37(1) && sample_pmic(0x1d52,&check) && check==1;
    if(on)delay(12000);
    bool off=false;
    for(unsigned i=0;i<3 && !off;i++)off=set37(0)&&sample_pmic(0x1d52,&check)&&check==0;
    redwood_host_keep_add("G37 VIBR pulse on=%u off=%u",on?1u:0u,off?1u:0u);
}''')
  sub('if(keylines++<40)', 'if(pulse37 && button==REDWOOD_BUTTON_VOLUME_DOWN && pressed)vibr37();\n    if(keylines++<40)')
  sub('    prev=top;\n    redwood_host_keep_add', '''    int requested=0;unsigned sel=0,en=0;
    pulse37=pm && PE_parse_boot_argn("gold_vib",&requested,sizeof(requested)) && requested==1 &&
        sample_pmic(0x1fae,&sel) && sample_pmic(0x1d52,&en);
    redwood_host_keep_add("G37 VIBR sel=%x en=%x probe=%u",sel,en,pulse37?1u:0u);
    prev=top;
    redwood_host_keep_add''')
 elif n=='redwood_backlight.c':
  sub('gpio = ml_io_map(GPIO_PHYS, GPIO_SIZE);','''if(PE_parse_boot_argn("gold_keys",&arg,sizeof(arg)) && arg==1){
        printf("G37 gold: skip Xaga RT4831/TFA9873, keep inherited panel brightness and audio pins\\n");
        return;
    }
    gpio = ml_io_map(GPIO_PHYS, GPIO_SIZE);''')
 elif n=='redwood_audio.c':
  sub('static void\naudio_report(', 'extern void redwood_host_keep_add(const char *,...) __printflike(1,2);\nstatic void\naudio_report(')
  sub('printf("redwood-audio: %llu.%02llu s written",', '''static unsigned reports37;
    if(sound && reports37++<8)redwood_host_keep_add("G37 output PCM frames=%llu active=%llu peak=%u lost=%llu",frames,sound,loudest,lost);
    printf("redwood-audio: %llu.%02llu s written",''')
 elif n=='MiniIOMobileFramebuffer.cpp':
  a=s.index('\tuint32_t rb = ',s.index('blend(uint32_t a'));b=s.index('\n}',a)
  s=s[:a]+'''    /* One multiply for four independent 16-bit lanes, scalar AArch64. */
    const uint64_t mask=0x00ff00ff00ff00ffULL;
    uint64_t x=((uint64_t)a | ((uint64_t)a<<24))&mask;
    uint64_t y=((uint64_t)b | ((uint64_t)b<<24))&mask;
    uint64_t v=(((x<<8)+(y-x)*w)>>8)&mask;
    return (uint32_t)(v | (v>>24));'''+s[b:]
  sub('mixed[c] = blend(a, b, weight);','mixed[c] = (a==b) ? a : blend(a, b, weight);')
  sub('out[i] = blend(a, from[c + (w != 0)], w);','uint32_t b = from[c + (w != 0)];\n                out[i] = (a==b) ? a : blend(a,b,w);')
  sub('if (cx', 'if (cx') if False else None
  sub('g34reports++<80','g34reports++<150');sub('G35 frames=', 'G37 frames=')
  sub('if (fBeat == 0', 'if (fBeat == 0') if False else None
 elif n=='mtkloader.c':
  s=s.replace('GOLD36','GOLD37');sub('out("G36 root=sd0 auxiliary md1=");','out("G37 gold board DRAM=6144 MiB; XNU contiguous=3071 MiB; reserved regions excluded below 4GiB\\n");out("G36 root=sd0 auxiliary md1=");')
 assert s!=old;Path(n).write_text(s);(W/(n+'.patch')).write_text(''.join(difflib.unified_diff(old.splitlines(True),s.splitlines(True))))
