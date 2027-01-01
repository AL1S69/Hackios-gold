#define C54_PWR (G16_SPM+0x304u)
#define C54_RST 0x10007018u
#define C54_CPU (1u<<12)
static void sync54(void){
#ifndef MOCK54
    __asm__ volatile("dsb sy" ::: "memory");
#endif
}
static int poll54(unsigned addr,unsigned mask,unsigned want){
    for(unsigned i=0;i<500;i++){
        unsigned v=rd32(addr);if(v==~0u)return 0;
        if((v&mask)==want)return 1;
        dbg_delay_us(10);
    }return 0;
}
static int ack54(unsigned want){
    for(unsigned i=0;i<500;i++){
        unsigned a=rd32(G16_SPM+0x16c),b=rd32(G16_SPM+0x170);
        if(a==~0u||b==~0u)return 0;
        if((a&2)==want&&(b&2)==want)return 1;
        dbg_delay_us(10);
    }return 0;
}
static int pm54(unsigned reg,unsigned *v){
    uint16_t x;if(!g17_read(reg,&x)||x==65535)return 0;*v=x;return 1;
}
static int rail54(unsigned reg,unsigned on){
    unsigned c,m;
    if((reg!=0x1c2e && reg!=0x1be2)||on>1||!pm54(reg,&c)||c>1||!g17_wait(0))return 0;
    wr32(G17_WRAP+0x884,on);sync54();wr32(G17_CMD,(1u<<29)|reg);sync54();dbg_delay_us(300);
    for(unsigned i=0;i<25;i++){
        if(!pm54(reg,&c)||!pm54(reg+4,&m))return 0;
        if(c==on&&(m&1)==on)return 1;
        dbg_delay_us(40);
    }return 0;
}
static int drop54(unsigned reg){
    for(unsigned i=0;i<3;i++)if(rail54(reg,0))return 1;
    return 0;
}
/* Request ownership and MCU reset are invariant. RDY is sampled at
 * protection boundaries, not between ISO clear and RST_B assertion. */
static int held56(void){
    unsigned a=rd32(G16_INF+0x220),b=rd32(G16_INF+0x250),r=rd32(C54_RST);
    return a!=~0u && b!=~0u && r!=~0u && (r&C54_CPU) &&
           (a&0x46000)==0x46000 && (b&0x400);
}
static int guarded54(void){
    return held56() && poll54(G16_INF+0x228,0x46000,0x46000) &&
           poll54(G16_INF+0x258,0x400,0x400) && held56();
}
static void state56(unsigned phase){
    g16_field("G56 CONN phase=",phase);g16_field(" ctl=",rd32(C54_PWR));
    g16_field(" rst=",rd32(C54_RST));g16_field(" req=",rd32(G16_INF+0x220));
    g16_field("/",rd32(G16_INF+0x250));g16_field(" rdy=",rd32(G16_INF+0x228));
    g16_field("/",rd32(G16_INF+0x258));out("\n");plog_flush();
}
static int domain54(void);
#include "wifi55.h"
static int domain54(void){
    unsigned reset=rd32(C54_RST),spm=rd32(G16_SPM),req=rd32(G16_INF+0x220),req1=rd32(G16_INF+0x250);
    unsigned top=rd32(G16_SPM+0x178);
    g16_field("G56 CONN initial rst=",reset);g16_field(" spm=",spm);g16_field(" top=",top);
    g16_field(" req=",req);g16_field("/",req1);out("\n");plog_flush();
    if(!wifi52_off()||reset==~0u||spm==~0u||!(spm&1)||req==~0u||req1==~0u||top==~0u)return 0;
    reset&=0xffffff;
    const unsigned masks[]={0x42000,0x4000,0x400};unsigned added[3]={0};int ok=0;
    if(!(reset&C54_CPU)){wr32(C54_RST,0x88000000|reset|C54_CPU);sync54();}
    if((rd32(C54_RST)&0xffffff)!=(reset|C54_CPU))goto restore;
    /* scpsys MT6833_POWER_DOMAIN_CONN, three ordered SET/ACKs.
     * LK's request registers can be clear despite partial ACKs. */
    for(int i=0;i<3;i++){
        unsigned bank=i==2?8:0;
        added[i]=masks[i]&~(bank?req1:req);
        if(added[i]){wr32(G16_INF+0x2a0+bank,added[i]);sync54();}
        if(!poll54(G16_INF+(bank?0x258:0x228),masks[i],masks[i])){
            g16_field("G56 CONN protection timeout stage=",i);out("\n");goto restore;
        }
    }
    if(!guarded54()||!wifi52_off())goto restore;
    out("G56 CONN protected; requesting power\n");plog_flush();
    unsigned phase=1;
    const unsigned up[]={0x16,0x1e,0x0e};
    for(unsigned i=0;i<3;i++){
        phase=i+1;
        if(!held56()||rd32(C54_PWR)!=(i?up[i-1]:0x12))goto down;
        wr32(C54_PWR,up[i]);sync54();if(!poll54(C54_PWR,~0u,up[i]))goto down;
        if(i==1){if(!ack54(2))goto down;dbg_delay_us(100);}
    }
    phase=4;
    if(!held56()||!ack54(2)||rd32(C54_PWR)!=0xe)goto down;
    /* Xaga and mt6833-scpsys both complete these adjacent writes before
     * waiting for final readiness. Never release the separate MCU reset. */
    dbg_delay_us(1);
    wr32(C54_PWR,0xc);sync54();
    wr32(C54_PWR,0xd);sync54();dbg_delay_us(500);
    phase=5;
    if(!poll54(C54_PWR,~0u,0xd)||!ack54(2)||!held56())goto down;
    state56(phase);ok=1;
    phase=6;
    int ip=identify55();if(ip<0){state56(phase);return -1;}ok+=ip;
#ifndef MOCK54
    if(ip==2&&live59==59)return 3;
#endif
down:
    state56(phase);
    /* If RST_B never latched at 0xc, the domain is still in reset.
     * Reassert isolation before waiting for RDY, retaining both votes. */
    if(rd32(C54_PWR)==0xc && held56() && ack54(2)){
        wr32(C54_PWR,0xe);sync54();if(!poll54(C54_PWR,~0u,0xe))return -1;
        state56(0x0e);
    }
    /* Retry the ordered SET sequence if the island changed RDY as the
     * clocks settled. Never clear power with an unconfirmed barrier. */
    if(!guarded54() && (!held56() || !blocked55(1) || !guarded54())){
        state56(0xe0+phase);return -1;
    }
    unsigned v=rd32(C54_PWR);
    if(v!=0x12&&v!=0x16&&v!=0x1e&&v!=0xe&&v!=0xc&&v!=0xd)return -1;
    const unsigned seq[]={v|2,(v|2)&~1u,(v|0x12)&~1u,(v|0x12)&~5u,0x12};
    for(unsigned i=0;i<5;i++)if(seq[i]!=v){
        if(rd32(C54_PWR)!=v||!held56())return -1;
        wr32(C54_PWR,seq[i]);sync54();v=seq[i];if(!poll54(C54_PWR,~0u,v)){state56(0xd0+i);return -1;}
    }
    if(!ack54(0))return -1;
restore:
    if(!wifi52_off())return -1;
    for(int i=2;i>=0;i--)if(added[i]){wr32(G16_INF+(i==2?0x2ac:0x2a4),added[i]);sync54();}
    if(!poll54(G16_INF+0x220,0x46000,req&0x46000)||!poll54(G16_INF+0x250,0x400,req1&0x400))return -1;
    if(!(reset&C54_CPU)){
        unsigned cur=rd32(C54_RST)&0xffffff;if((cur&~C54_CPU)!=reset)return -1;
        wr32(C54_RST,0x88000000|reset);sync54();
    }
    if((rd32(C54_RST)&0xffffff)!=reset)return -1;
    return ok;
}
static int wifi54_cycle(void){
    unsigned id,sw,t,c,m,vote,vsel,aux,v13,rc=rd32(0x1000f804u);
    if(!wifi52_off()||rc==~0u||!(rc&1)||!pm54(8,&id)||id!=0x5930||!pm54(10,&sw)||sw!=0x5920||
       !pm54(0x40e,&t)||t!=0x5aa5||!pm54(0x1c2e,&c)||c||!pm54(0x1c32,&m)||(m&1)||
       !pm54(0x1be2,&c)||!pm54(0x1be6,&m)||!pm54(0x1bf4,&vote)||!pm54(0x1f98,&vsel)||
       !pm54(0x1c0c,&aux)||!pm54(0x1c20,&v13))return 0;
    g16_field("G56 WiFi VCN33_1 ctl=",c);g16_field(" vote=",vote);g16_field(" sel=",vsel);g16_field(" mon=",m);out("\n");plog_flush();
    if(c||((m|aux|v13)&1)||(vote&0x8000)||(vsel!=0xd00&&vsel!=0xf00))return 0;
    int stage=0;
    if(vsel==0xf00 && !select55(vsel,0xd00))goto restore_selector;
    if(rail54(0x1c2e,1)){
        stage=1;dbg_delay_us(300);
        unsigned current;
        if(!wifi52_off()||!pm54(0x1be2,&c)||c||!pm54(0x1be6,&m)||(m&1)||!pm54(0x1bf4,&vote)||(vote&0x8000)||!pm54(0x1f98,&current)||current!=0xd00)return -1;
        if(rail54(0x1be2,1)){
            stage=2;out("G56 WiFi VCN18+VCN33_1 ACK 3.3V selector\n");plog_flush();
            int result=pins55();if(result<0)return -1;stage+=result;
#ifndef MOCK54
            if(result==3&&live59==59)return 5;
#endif
        }
        if(!wifi52_off()||!drop54(0x1be2))return -1;
        dbg_delay_us(300);
    }
    if(!wifi52_off()||!drop54(0x1c2e))return -1;
restore_selector:
    if(!pm54(0x1f98,&t))return -1;
    if(t!=vsel && !select55(t,vsel))return -1;
    if(!pm54(0x1f98,&t)||t!=vsel)return -1;
    g16_field("G56 WiFi restored selector=",t);g16_field(" stage=",stage);out("\n");return stage;
}
