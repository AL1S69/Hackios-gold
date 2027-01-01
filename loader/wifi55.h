/* MT6833 + primary MT6631. All writes are before XNU, with the recovery
 * watcher armed. Gold57 runs only after IP and memory validation. */
static int select55(unsigned from,unsigned to){
    unsigned c,m,v,s;
    if(!((from==0xf00&&to==0xd00)||(from==0xd00&&to==0xf00)))return 0;
    if(!wifi52_off()||!pm54(0x1be2,&c)||c||!pm54(0x1be6,&m)||(m&1)||
       !pm54(0x1bf4,&v)||(v&0x8000)||!pm54(0x1f98,&s)||s!=from||!g17_wait(0))return 0;
    wr32(G17_WRAP+0x884,to);sync54();wr32(G17_CMD,(1u<<29)|0x1f98u);sync54();dbg_delay_us(300);
    return pm54(0x1f98,&s)&&s==to;
}
static int blocked55(int on){
    const unsigned mask[]={0x42000,0x4000,0x400};
    for(int j=0;j<3;j++){
        int i=on?j:2-j;
        unsigned bank=i==2?8:0;
        wr32(G16_INF+(on?0x2a0:0x2a4)+bank,mask[i]);sync54();
        /* MT6833 BUS_PROT_IGN: clear checks EN, not sticky RDY. Android
         * active RDY0 & 0x46000 = 0x44000 despite EN0 & 0x46000 = 0. */
        if(!poll54(G16_INF+(on?(bank?0x258:0x228):(bank?0x250:0x220)),mask[i],on?mask[i]:0))return 0;
    }
    return 1;
}
static int live55(void){
    unsigned r=rd32(C54_RST),a=rd32(G16_INF+0x220),b=rd32(G16_INF+0x250);
    return r!=~0u&&(r&C54_CPU)&&!(a&0x46000)&&!(b&0x400)&&rd32(C54_PWR)==13&&ack54(2)
        &&poll54(G16_INF+0x258,0x400,0)&&poll54(G16_INF+0x228,0x2000,0);
}
#ifndef MOCK54
#include "radio57.h"
#endif
static int identify55(void){
    /* Called only after both ACKs with reset still held. Restore protection
     * even if the first intermediate bus transition times out. */
    int found=0;
    if(!held56() || !ack54(2) || rd32(C54_PWR)!=13)return -1;
    if(blocked55(0)&&live55()){
        unsigned peri=rd32(0x10003314u);
        g16_field("G56 CONN peri=",peri);out("\n");plog_flush();
        if(peri!=~0u && !(peri&1)){
            wr32(0x10003314u,peri|1);sync54();dbg_delay_us(500);
            if((rd32(0x10003314u)&1)&&live55()){
                out("G56 CONN clock check\n");plog_flush();
                wr32(0x18007000u,0x30000);sync54();dbg_delay_us(200);
                unsigned clk=rd32(0x18007000u);g16_field("G56 CONN clock=",clk);
                if(clk!=~0u&&(clk&0x30000)==0x30000 && live55()){
                    unsigned ip=rd32(0x180b1010u);g16_field(" ip=",ip);
                    if(ip==0x100a0000 && live55() && rd32(0x180b1010u)==ip){
                        unsigned hw=rd32(0x18002000u),fw=rd32(0x18002004u);
                        g16_field(" hw=",hw);g16_field(" rom=",fw);found=1;
#ifndef MOCK54
                        if(hw==0x8a00&&fw==0x8a00){out("\n");plog_flush();int run=radio57();if(run<0)return -1;if(run==2)return 2;}
#endif
                    }
                }
                out("\n");plog_flush();
            }
            unsigned now=rd32(0x10003314u);if(now==~0u)return -1;
            wr32(0x10003314u,now&~1u);sync54();if(rd32(0x10003314u)&1)return -1;
        }
    }
    if(!found)state56(0x60);
    if(!blocked55(1)||!guarded54())return -1;
    return found;
}
static int pins55(void){
    const unsigned addr[]={0x10005480,0x10005490,0x11ea0000,0x11ea0010};
    const unsigned mask[]={0x77777777,7,0x3fff8000,0xfff};
    const unsigned value[]={0x11111111,1,0x09048000,0};
    unsigned old[4],next[4];int n=0,result=0;
    for(int i=0;i<4;i++){
        old[i]=rd32(addr[i]);if(old[i]==~0u)return 0;
        if(i<2 && (old[i]&mask[i]) && (old[i]&mask[i])!=value[i])return 0;
        next[i]=(old[i]&~mask[i])|value[i];
    }
    for(int i=0;i<4;i++){
        if(rd32(addr[i])!=old[i])goto restore_pins;
        n=i+1;if(next[i]!=old[i]){wr32(addr[i],next[i]);sync54();}
        if(rd32(addr[i])!=next[i])goto restore_pins;
    }
    dbg_delay_us(150);result=domain54();if(result<0)return -1;
#ifndef MOCK54
    if(result==3&&live59==59)return 3;
#endif
restore_pins:
    if(!wifi52_off())return -1;
    while(n){int i=--n;if(next[i]==old[i])continue;
        unsigned cur=rd32(addr[i]);if(cur==~0u)return -1;
        if((cur&mask[i])==(old[i]&mask[i]))continue;
        if((cur&mask[i])!=value[i])return -1;
        wr32(addr[i],(cur&~mask[i])|(old[i]&mask[i]));sync54();
        if((rd32(addr[i])&mask[i])!=(old[i]&mask[i]))return -1;
    }return result;
}
