from pathlib import Path
import difflib
W=Path(__file__).resolve().parent
for n in ['keys34.c','redwood_xaga_battery.c','redwood_battery.c','MiniIOMobileFramebuffer.cpp','inject.c','inject_sb.c','mtkloader.c']:
 old=s=((W.parent/'gold34' if n=='keys34.c' else W)/n).read_text()
 def sub(a,b):
  global s
  assert s.count(a)==1,a
  s=s.replace(a,b)
 if n=='keys34.c':
  sub('reg!=0x2a','reg!=0x2a && reg!=0x5aa && reg!=0xd9a && reg!=0xe0a')
  sub('static void keythread34', '''/* Share the one PMIF reader with keys. No latch, charger or RTC writes. */
extern void gold35_capacity(int soc,int present);
static int gold35_decode(unsigned rtc,unsigned fg,unsigned det){
    if(det==65535 || (det&2))return -1;
    unsigned ui=(rtc>>8)&127,raw=(fg>>9)&127;
    if((rtc&0x8000) && ui<=100)return (int)ui;
    return raw>0 && raw<=100 ? (int)raw : -1;
}
static void gold35_sample(void){
    static int prior=-2;static unsigned repeats,failures,logs;
    unsigned rtc=0,fg=0,det=0;
    if(!sample_pmic(0xe0a,&det)||!sample_pmic(0x5aa,&rtc)||!sample_pmic(0xd9a,&fg)){
        repeats=0;if(++failures==3){gold35_capacity(-1,0);redwood_host_keep_add("G35 battery unavailable");}return;
    }
    failures=0;
    int soc=gold35_decode(rtc,fg,det);
    if(prior!=soc){prior=soc;repeats=0;}
    if(++repeats==2)gold35_capacity(soc,det!=65535 && !(det&2));
    if(repeats<=2 || logs<5){redwood_host_keep_add("G35 battery present=%u rtc=%x fg=%u soc=%d sample=%u",det!=65535 && !(det&2)?1u:0u,rtc>>8,fg>>9,soc,repeats);logs++;}
}
static void keythread34''')
  sub('    for(;;){','    unsigned count=0;\n    for(;;){')
  sub('if(!pm)continue;', 'if(!pm)continue;\n        if(count==0 || count==12 || count%1200==0)gold35_sample();\n        count++;')
  sub('redwood_host_keep_add("G34 PMIC polling stopped");','gold35_capacity(-1,0);redwood_host_keep_add("G34 PMIC polling stopped");')
 elif n=='redwood_xaga_battery.c':
  sub('redwood_xaga_battery_init(void)\n{','''redwood_xaga_battery_init(void)
{
    /* Gold does not have Xaga's MT6375. Do not configure its GPIO pins. */
    uint32_t gold=0;
    if(PE_parse_boot_argn("gold_keys",&gold,sizeof(gold)) && gold==1)return;''')
  s='#include <pexpert/pexpert.h>\n'+s
 elif n=='redwood_battery.c':
  s+='''
/* Only capacity and presence are known. No charge direction or temperature implied. */
void gold35_capacity(int soc,int present);
void gold35_capacity(int soc,int present){
    battery_present=present==1;
    battery_charger_present=-1;battery_charging=-1;
    battery_soc_percent=present && soc>=0 && soc<=100 ? soc : -1;
}
'''
 elif n=='MiniIOMobileFramebuffer.cpp':
  a=s.index('\t\tuint64_t period, aim, next;');b=s.index('\t\t\tclock_delay_until(next);',a)
  s=s[:a]+'''        uint64_t period, next;
        nanoseconds_to_absolutetime(NSEC_PER_SEC / refreshHz(), &period);
        next = fBeat + period;
        fReady = began;
        /* Already late: present now instead of slipping to the following beat. */
        if (!fBeat || next <= began || next - began > period) {
            fBeat = began;
        } else {
'''+s[b:]
  sub('G34 frames=', 'G35 frames=')
  sub('mixed[c] = a == b ? a : blend(a, b, weight);','mixed[c] = blend(a, b, weight);')
  sub('out[i] = w == 0 || a == from[c + 1] ? a : blend(a, from[c + 1], w);','out[i] = blend(a, from[c + (w != 0)], w);')
 elif n=='inject.c':
  sub('1.0/60.0','1.0/90.0');sub('"CA_HEARTBEAT_RATE","60"','"CA_HEARTBEAT_RATE","90"');sub('0p0166667','0p0111111');sub('G34 target=60','G35 target=90');sub(' gold_hz=60 ',' gold_hz=90 ')
 elif n=='inject_sb.c':
  sub('battery_lvl = (IMP)original_battery_level;', '''gold_note("G35 battery UI soc=%d present=%d get=%d set=%d level=%d",sysctl_int("kern.redwood.battery_soc"),sysctl_int("kern.redwood.battery_present"),original_battery_view_charge_percent!=NULL,original_battery_view_set_charge_percent!=NULL,original_battery_level!=NULL);
    battery_lvl = (IMP)original_battery_level;''')
 elif n=='mtkloader.c':s=s.replace('GOLD34','GOLD35')
 assert old!=s;Path(n).write_text(s);(W/(n+'.patch')).write_text(''.join(difflib.unified_diff(old.splitlines(True),s.splitlines(True))))
PY=None
