/* gold_vib=2, MT6359P only. The Android regulator-vibrator board profile specifies 3.0V.
 * Change the selector only when disabled, restore it after verifying the output is off. */
static bool pulse37;
static unsigned hits41,cool41;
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
        if(live)IOSleep(hits41==0?80:45);
    }
    for(unsigned j=0;j<3 && !off;j++)off=write44(0x1d52,0)&&rail44(0);
    if(off)restored=sel==0xb00 || write44(0x1fae,sel);
    hits41++;cool41=65;pulse37=live && off && restored && hits41<6;
    redwood_host_keep_add("G44 motor #%u orig=%x set3v=%u enable=%u monitor=%u off=%u restored=%u",hits41,sel,selected?1u:0u,on?1u:0u,live?1u:0u,off?1u:0u,restored?1u:0u);
}
