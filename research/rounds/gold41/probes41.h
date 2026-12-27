/* gold_diag=1: read-only, serialised with key sampling. No reads of off-domain peripherals. */
static vm_offset_t spm41,dsi41;
static bool diag41;
static unsigned level41;
static inline unsigned r41(vm_offset_t p,unsigned off){return *(volatile uint32_t *)(p+off);}
static void probe41(unsigned tick){
    if(!diag41)return;
    unsigned a=r41(spm41,0x16c),b=r41(spm41,0x170),both=a&b;
    if(a==~0u || b==~0u){diag41=false;return;}
    redwood_host_keep_add("G41 power t=%u status=%x/%x display=%u audio=%u wifi_bt=%u ctl=%x/%x",tick,a,b,(both>>21)&1,(both>>22)&1,(both>>1)&1,r41(spm41,0x358),r41(spm41,0x304));
    if(dsi41 && (both&(1u<<21)) && (r41(spm41,0x354)&0x1f)==0xd){
        unsigned mode=r41(dsi41,0x14)&3,act=r41(dsi41,0x2c)&65535;
        unsigned fp=r41(dsi41,0x28)&65535,sa=r41(dsi41,0x20)&65535,bp=r41(dsi41,0x24)&65535;
        unsigned nominal=mode && act==2400 && sa==4 && bp==8 ? (fp==2452?60:fp==828?90:fp==20?120:0):0;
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
