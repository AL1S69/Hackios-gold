/* Gold MT6833: KPD matrix 0 and MT6359-family TOPSTATUS. VIBR uses the board selector only for a bounded pulse. */
#include <kern/clock.h>
#include <kern/thread.h>
#include <libkern/libkern.h>
#include <mach/mach_types.h>
#include <pexpert/pexpert.h>
#include <sys/redwood_input.h>
#include <sys/systm.h>
#include <sys/conf.h>
#include <miscfs/devfs/devfs.h>
#include <sys/uio.h>
extern vm_offset_t ml_io_map(vm_offset_t,vm_size_t);
extern void IOSleep(unsigned int);
extern void redwood_host_keep_add(const char *,...) __printflike(1,2);
static vm_offset_t gw,gk;
static inline unsigned wrap_read(unsigned o){return *(volatile uint32_t *)(gw+o);}
static inline void wrap_cmd(unsigned o,unsigned v){*(volatile uint32_t *)(gw+o)=v;__asm__ volatile("dsb sy" ::: "memory");}
static bool wait_wrap(unsigned want){
    for(unsigned i=0;i<500;i++){unsigned r=wrap_read(0x8a8);if(r==~0u)return false;if(((r>>1)&7)==want)return true;delay(1);}return false;
}
static bool sample_pmic(unsigned reg,unsigned *v){
    if((reg!=0x40e && reg!=8 && reg!=0x2a && reg!=0x5aa && reg!=0xd9a && reg!=0xe0a && reg!=0x1d52 && reg!=0x1fae && reg!=0x1d56 && reg!=0x592 && reg!=0x594 && reg!=0x596 && reg!=0x598 && reg!=0x59c && reg!=0x59e && reg!=0x230c && reg!=0x2388 && reg!=0x2508 && reg!=0x2588 && reg!=0x2594 && reg!=0xd8a && reg!=0xa88 && reg!=0x1088)||!wait_wrap(0))return false;
    wrap_cmd(0x880,reg);if(!wait_wrap(6))return false;
    *v=wrap_read(0x894)&65535;wrap_cmd(0x8a4,1);return wait_wrap(0);
}
struct debounce34 {unsigned up,changed;bool held;};
static unsigned keylines;
/* gold_diag=1: read-only, serialised with key sampling. No reads of off-domain peripherals. */
static vm_offset_t spm41,dsi41;
static bool diag41;

static inline unsigned r41(vm_offset_t p,unsigned off){return *(volatile uint32_t *)(p+off);}
static unsigned prevStatus42;
static void probe41(unsigned tick){
    if(!diag41)return;
    unsigned a=r41(spm41,0x16c),b=r41(spm41,0x170),both=a&b;
    if(a==~0u || b==~0u){diag41=false;return;}
    redwood_host_keep_add("G41 power t=%u status=%x/%x display=%u audio=%u wifi_bt=%u ctl=%x/%x",tick,a,b,(both>>21)&1,(both>>22)&1,(both>>1)&1,r41(spm41,0x358),r41(spm41,0x304));
    unsigned status42=both&0x600002;
    if(status42!=prevStatus42 || tick==24){
        redwood_host_keep_add("G42 domains wifi_bt=%u conn_ctl=%x audio=%u disp=%u mismatch=%x",(both>>1)&1,r41(spm41,0x304),(both>>22)&1,(both>>21)&1,(a^b)&0x600002);
        prevStatus42=status42;
    }
    if(dsi41 && (both&(1u<<21)) && (r41(spm41,0x354)&0x1f)==0xd){
        unsigned mode=r41(dsi41,0x14)&3,act=r41(dsi41,0x2c)&65535;
        unsigned fp=r41(dsi41,0x28)&65535,sa=r41(dsi41,0x20)&65535,bp=r41(dsi41,0x24)&65535;
        unsigned nominal=mode && act==2400 && sa==4 && bp==8 ? (fp==2452?60:fp==828?90:fp==20?120:0):0;
        unsigned confirm=r41(dsi41,0x28)&65535;
        if(confirm!=fp)nominal=0;
        redwood_host_keep_add("G42 N17 VFP=%u/%u table=%u target60=%s mode=%u",fp,confirm,nominal,nominal==60?"match":"unconfirmed",mode);
        redwood_host_keep_add("G41 DSI mode=%u active=%u vsa=%u vbp=%u vfp=%u hfp_wc=%x table_hz=%u",mode,act,sa,bp,fp,r41(dsi41,0x58),nominal);
    }else redwood_host_keep_add("G41 DSI not ready; read skipped");
    unsigned clk=0,afe=0,adc=0,dac=0,rcv=0;
    bool ok=sample_pmic(0x230c,&clk)&&sample_pmic(0x2388,&afe)&&sample_pmic(0x2508,&adc)&&sample_pmic(0x2588,&dac)&&sample_pmic(0x2594,&rcv);
    redwood_host_keep_add("G41 codec ok=%u clkpd=%x UL_DL=%x ADC=%x DAC=%x DEC6=%x",ok?1u:0u,clk,afe,adc,dac,rcv);
    unsigned car=0,cur=0,vol=0;
    ok=sample_pmic(0xd9a,&car)&&sample_pmic(0xd8a,&cur)&&sample_pmic(0x1088,&vol);
    redwood_host_keep_add("G41 battery raw ok=%u con0_soc=%u current=%x adc0=%x",ok?1u:0u,car>>9,cur,vol);
}
static void setup41(void){
    unsigned on=0,spm=0,dsi=0;
    if(!PE_parse_boot_argn("gold_diag",&on,sizeof(on))||on!=1)return;
    if(!PE_parse_boot_argn("gold_spm",&spm,sizeof(spm))||spm!=0x10006000 || !PE_parse_boot_argn("gold_dsi",&dsi,sizeof(dsi))||dsi!=0x14013000)return;
    spm41=ml_io_map(spm,0x1000);dsi41=ml_io_map(dsi,0x1000);
    diag41=spm41 && spm41!=(vm_offset_t)-1;
    if(dsi41==(vm_offset_t)-1)dsi41=0;
}

/* gold_vib=2, MT6359P only. The Android regulator-vibrator board profile specifies 3.0V.
 * Change the selector only when disabled, restore it after verifying the output is off. */
static bool pulse37;
static unsigned hits41,cool41,window63;
static bool write44(unsigned reg,unsigned value){
    if(!((reg==0x1d52 && value<=1) || (reg==0x1fae && (value==0x900 || value==0xb00))))return false;
    if(!wait_wrap(0))return false;
    wrap_cmd(0x884,value);wrap_cmd(0x880,(1u<<29)|reg);delay(60);
    unsigned verify=0;
    return wait_wrap(0) && sample_pmic(reg,&verify) && verify==value;
}
static bool rail44(unsigned wanted){
    for(unsigned i=0;i<20;i++){
        unsigned m=0;if(!sample_pmic(0x1d56,&m)||m==65535)return false;
        if((m&1)==wanted)return true;
        delay(100);
    }return false;
}
static void vibr37(void){
    unsigned sel=0,en=0,id=0;
    pulse37=false;
    if(!sample_pmic(8,&id)||id!=0x5930||!sample_pmic(0x1fae,&sel)||!sample_pmic(0x1d52,&en)||
       (sel!=0x900 && sel!=0xb00)||en||!rail44(0)){
        redwood_host_keep_add("G44 motor skip id=%x sel=%x en=%x",id,sel,en);return;
    }
    bool selected=sel==0xb00 || write44(0x1fae,0xb00);
    bool on=false,live=false,off=false,restored=false;
    if(selected){
        on=write44(0x1d52,1);live=on && rail44(1);
        if(live)IOSleep(35);
    }
    for(unsigned j=0;j<3 && !off;j++)off=write44(0x1d52,0)&&rail44(0);
    if(off)restored=sel==0xb00 || write44(0x1fae,sel);
    hits41++;window63++;cool41=65;pulse37=live && off && restored;
    redwood_host_keep_add("G44 motor #%u orig=%x set3v=%u enable=%u monitor=%u off=%u restored=%u",hits41,sel,selected?1u:0u,on?1u:0u,live?1u:0u,off?1u:0u,restored?1u:0u);
}
/* Only the key thread owns motor state. No user-specified duration or voltage. */
static unsigned tap47;
static int open47(__unused dev_t d,__unused int f,__unused int t,__unused struct proc *p){return 0;}
static int write47(__unused dev_t d,struct uio *u,__unused int flags){
    unsigned char b[2];if(uio_resid(u)!=2)return EINVAL;
    int err=uiomove((caddr_t)b,2,u);if(err)return err;
    if(b[0]!=0xaa || b[1]!=1)return EINVAL;
    return __atomic_exchange_n(&tap47,1u,__ATOMIC_ACQ_REL)?EBUSY:0;
}
static const struct cdevsw motor47={
    .d_open=open47,.d_close=open47,.d_read=eno_rdwrt,.d_write=write47,
    .d_ioctl=eno_ioctl,.d_stop=eno_stop,.d_reset=eno_reset,.d_select=eno_select,
    .d_mmap=eno_mmap,.d_strategy=eno_strat,.d_type=0
};
static void key34(struct debounce34 *s,unsigned button,bool pressed){
    /* Do not synthesize a press from a stuck line or a key held during boot. */
    if(s->up<5){s->up=pressed?0:s->up+1;return;}
    if(pressed==s->held){s->changed=0;return;}
    if(++s->changed<2)return;
    s->changed=0;s->held=pressed;
    redwood_touch_post(pressed?REDWOOD_BUTTON_DOWN:REDWOOD_BUTTON_UP,button,0,0);
    if(pulse37 && window63<6 && !cool41 && (button==REDWOOD_BUTTON_VOLUME_DOWN || button==REDWOOD_BUTTON_VOLUME_UP) && pressed)vibr37();
    if(keylines++<40)redwood_host_keep_add("G34 key=%u down=%u",button,pressed?1u:0u);
}
/* Share the one PMIF reader with keys. No latch, charger or RTC writes. */
extern void gold35_capacity(int soc,int present);
static int gold35_decode(unsigned rtc,unsigned fg,unsigned det){
    if(det==65535 || (det&2))return -1;
    unsigned ui=(rtc>>8)&127,raw=(fg>>9)&127;
    if((rtc&0x8000) && ui<=100)return (int)ui;
    return raw>0 && raw<=100 ? (int)raw : -1;
}
#include "gold_voltage.h"
extern void gold50_capacity(int,int,int);
static int gold50_vbat(void){
    unsigned id=0,adc=0;
    if(!sample_pmic(8,&id)||id!=0x5930||!wait_wrap(0))return -1;
    /* Only request a one-shot battery voltage conversion. */
    wrap_cmd(0x884,1);wrap_cmd(0x880,(1u<<29)|0x1108u);delay(1600);
    for(unsigned i=0;i<25;i++){
        if(!sample_pmic(0x1088,&adc))return -1;
        if(adc&0x8000)return gold_mv(adc);
        delay(100);
    }
    return -1;
}
static void gold35_sample(void){
    static int prior=-2;static unsigned repeats,failures,logs;
    unsigned rtc=0,fg=0,det=0;
    if(!sample_pmic(0xe0a,&det)||!sample_pmic(0x5aa,&rtc)||!sample_pmic(0xd9a,&fg)){
        repeats=0;if(++failures==3){gold35_capacity(-1,0);redwood_host_keep_add("G35 battery unavailable");}return;
    }
    failures=0;
    int soc=gold35_decode(rtc,fg,det);
    static int filtered=-1;static unsigned invalid,estlogs;
    if(soc<0 && det!=65535 && !(det&2)){
        prior=-2;repeats=0;
        int mv=gold50_vbat();
        if(mv<0){if(++invalid>=3){gold35_capacity(-1,1);filtered=-1;}return;}
        invalid=0;filtered=filtered<0?mv:(3*filtered+mv+2)/4;
        soc=gold_estimate(filtered);gold50_capacity(soc,1,filtered);
        if(estlogs++<16)redwood_host_keep_add("G50 battery ADC mv=%d filtered=%d estimated=%d",mv,filtered,soc);
        return;
    }
    filtered=-1;invalid=0;
    if(prior!=soc){prior=soc;repeats=0;}
    if(++repeats==2)gold35_capacity(soc,det!=65535 && !(det&2));
    if(repeats<=2 || logs<5){redwood_host_keep_add("G35 battery present=%u rtc=%x fg=%u soc=%d sample=%u",det!=65535 && !(det&2)?1u:0u,rtc>>8,fg>>9,soc,repeats);logs++;}
}
/* MT6359P calendar fields are binary, year 0 = 1968. */
static bool leap38(unsigned y){return y%4==0 && (y%100!=0 || y%400==0);}
static uint64_t utc38(unsigned y,unsigned m,unsigned d,unsigned h,unsigned min,unsigned sec){
    static const unsigned char days[]={31,28,31,30,31,30,31,31,30,31,30,31};
    if(y<2022 || y>2095 || m<1 || m>12 || !d || d>(unsigned)days[m-1]+(m==2 && leap38(y)) || h>23 || min>59 || sec>59)return 0;
    uint64_t total=d-1;
    for(unsigned i=1970;i<y;i++)total+=365+leap38(i);
    for(unsigned i=1;i<m;i++)total+=days[i-1]+(i==2 && leap38(y));
    return ((total*24+h)*60+min)*60+sec;
}
static uint64_t rtc38(void){
    static const unsigned reg[]={0x592,0x594,0x596,0x598,0x59c,0x59e,0x592};
    unsigned a[7];
    for(unsigned t=0;t<3;t++){
        for(unsigned i=0;i<7;i++)if(!sample_pmic(reg[i],&a[i])||a[i]==65535)return 0;
        if((a[0]&63)!=(a[6]&63))continue;
        return utc38(1968+(a[5]&127),a[4]&15,a[3]&31,a[2]&31,a[1]&63,a[0]&63);
    }
    return 0;
}
static void setclock38(void){
    clock_sec_t before=0,after=0;clock_usec_t us=0;
    clock_get_calendar_microtime(&before,&us);
    uint64_t a=rtc38(),b=rtc38();
    if(!a || b<a || b-a>1 || before>=1640995200){redwood_host_keep_add("G38 RTC skipped valid=%u existing=%llu",a&&b>=a&&b-a<=1?1u:0u,(unsigned long long)before);return;}
    clock_set_calendar_microtime((clock_sec_t)b,0);
    clock_get_calendar_microtime(&after,&us);
    redwood_host_keep_add("G38 RTC epoch=%llu clock=%llu",(unsigned long long)b,(unsigned long long)after);
}

static void keythread34(__unused void *arg,__unused wait_result_t reason){
    struct debounce34 keys[3]={{0}};
    unsigned test=0,id=0,top=0,changes=0,prev=0;
    unsigned wrap=0,keypad=0;
    if(!PE_parse_boot_argn("gold_wrap",&wrap,sizeof(wrap)) || !PE_parse_boot_argn("gold_kpd",&keypad,sizeof(keypad)) ||
       wrap!=0x10026000 || keypad!=0x10010000){redwood_host_keep_add("G38 board resources rejected");return;}
    gw=ml_io_map(wrap,0x1000);gk=ml_io_map(keypad,0x1000);
    bool pm=gw && sample_pmic(0x40e,&test) && test==0x5aa5 && sample_pmic(8,&id) && id==0x5930 && sample_pmic(0x2a,&top) && top!=65535;
    if(pm)setup41();
    int use_rtc=0;
    if(pm && PE_parse_boot_argn("gold_rtc",&use_rtc,sizeof(use_rtc)) && use_rtc==1)setclock38();
    int requested=0;unsigned sel=0,en=0;
    /* gold_vib=0: no motor access, 1: inspect only, 2: at most six short pulses per 2500 polling ticks. */
    pulse37=false;
    if(pm && PE_parse_boot_argn("gold_vib",&requested,sizeof(requested)) && (requested==1 || requested==2)){
        unsigned mon=0;
        bool ok=sample_pmic(0x1fae,&sel) && sample_pmic(0x1d52,&en) && sample_pmic(0x1d56,&mon);
        pulse37=ok && requested==2 && (sel==0x900 || sel==0xb00) && en==0 && mon!=65535 && !(mon&1);
        redwood_host_keep_add("G38 VIBR level=%d read=%u sel=%x en=%x mon=%x armed=%u",requested,ok?1u:0u,sel,en,mon,pulse37?1u:0u);
    }
    if(pulse37){
        int major=cdevsw_add(-1,&motor47);
        int ready=major>=0 && devfs_make_node(makedev(major,0),DEVFS_CHAR,501,GID_WHEEL,0200,"redwood-haptic-motor")!=NULL;
        redwood_host_keep_add("G47 motor node=%d",ready);
    }
    prev=top;
    redwood_host_keep_add("G34 keys PMIC=%x valid=%u top=%x KPD=%x",id,pm?1u:0u,top,gk?(unsigned)*(volatile uint16_t*)(gk+4):0u);
    unsigned count=0;
    for(;;){
        IOSleep(12);
        if(cool41)cool41--;
        if(count && !(count%2500))window63=0;
        if(pm && count%160==0){
            extern void gold63_cable(int);
            static int last=-2;static unsigned rounds;
            unsigned a=0,b=0,cur=0;
            int cable=sample_pmic(0xa88,&a)&&a!=65535&&sample_pmic(0xa88,&b)&&a==b?(int)(a&1):-1;
            if(last!=cable||rounds++%30==0){
                bool read63=sample_pmic(0xd8a,&cur);
                redwood_host_keep_add("G63 CHRDET=%d raw=%x FG=%x valid=%d",cable,a,cur,read63?1:0);
                last=cable;
            }
            gold63_cable(cable);
        }
        if(__atomic_exchange_n(&tap47,0u,__ATOMIC_ACQ_REL) && pm && pulse37 && window63<6 && !cool41){
            redwood_host_keep_add("G47 long press -> PMIF");vibr37();
        }
        if(gk)key34(&keys[2],REDWOOD_BUTTON_VOLUME_DOWN,!(*(volatile uint16_t*)(gk+4)&1));
        if(!pm)continue;
        if(count==0 || count==12 || count%1200==0)gold35_sample();
        if(count==24 || count==2400 || count==9600 || count==16000 || count==24000 || count==36000 || count==48000)probe41(count);
        count++;
        if(!sample_pmic(0x2a,&top)||top==65535){
            for(unsigned j=0;j<2;j++)if(keys[j].held)redwood_touch_post(REDWOOD_BUTTON_UP,j+1,0,0);
            pulse37=false;gold35_capacity(-1,0);redwood_host_keep_add("G34 PMIC polling stopped");pm=false;continue;
        }
        if(((prev^top)&10)&&changes++<16)redwood_host_keep_add("G34 TOPSTATUS=%x",top);
        prev=top;
        key34(&keys[0],REDWOOD_BUTTON_LOCK,!(top&2));
        key34(&keys[1],REDWOOD_BUTTON_VOLUME_UP,!(top&8));
    }
}
void redwood_xaga_keys_init(void){
    int on=0,board=0;thread_t th;
    if(!PE_parse_boot_argn("gold_board",&board,sizeof(board)) || board!=6833)return;
    if(PE_parse_boot_argn("gold_keys",&on,sizeof(on)) && on==1 && kernel_thread_start(keythread34,NULL,&th)==KERN_SUCCESS)thread_deallocate(th);
}
