/* Gold MT6833 + MT6359P, primary A-die MT6631. Only the first fixed
 * regulator in Xiaomi's consys_adie_chipid_checking_flow is exercised.
 * No access to gated CONN, no reset release, firmware DMA or RF transmit. */
static int wifi52_off(void){
    uint32_t a=rd32(G16_SPM+0x16c),b=rd32(G16_SPM+0x170);
    return a!=~0u && b!=~0u && !((a|b)&2) && rd32(G16_SPM+0x304)==0x12;
}
static int wifi52_set(unsigned on){
    if(on>1 || !g17_wait(0))return 0;
    wr32(G17_WRAP+0x884,on);wr32(G17_CMD,(1u<<29)|0x1c2eu);
    dbg_delay_us(300);
    for(unsigned i=0;i<25;i++){
        uint16_t ctrl,mon;
        if(!g17_read(0x1c2e,&ctrl)||!g17_read(0x1c32,&mon)||mon==65535)return 0;
        if(ctrl==on && (mon&1)==on)return 1;
        dbg_delay_us(40);
    }
    return 0;
}
static int wifi52_cycle(void){
    uint16_t id,sw,t,ctrl,mon,bt,wifi,v13;
    if(!wifi52_off() || !g17_read(0x40e,&t)||t!=0x5aa5||!g17_read(8,&id)||id!=0x5930||
       !g17_read(10,&sw)||sw!=0x5920||!g17_read(0x1c2e,&ctrl)||!g17_read(0x1c32,&mon)||
       !g17_read(0x1be6,&bt)||!g17_read(0x1c0c,&wifi)||!g17_read(0x1c20,&v13))return 0;
    g16_field("G52 WiFi VCN18=",ctrl);g16_field(" mon=",mon);g16_field(" VCN33_1=",bt);
    g16_field(" VCN33_2=",wifi);g16_field(" VCN13=",v13);out("\n");
    g16_field("G52 WiFi prot_req=",rd32(G16_INF+0x220));g16_field("/",rd32(G16_INF+0x250));
    g16_field(" ack=",rd32(G16_INF+0x228));g16_field("/",rd32(G16_INF+0x258));
    g16_field(" remap=",rd32(G16_INF+0x380));g16_field(" peri=",rd32(G16_INF+0x388));
    g16_field(" rc=",rd32(0x1000f804u));out("\n");plog_flush();
    if(ctrl || ((mon|bt|wifi|v13)&1) || !wifi52_off())return 0;
    if(!g17_read(0x1c2e,&ctrl)||ctrl||!g17_read(0x1c32,&mon)||(mon&1))return 0;
    int live=wifi52_set(1);
    /* Restore even after an ACK timeout; never touch another rail or selector. */
    for(unsigned j=0;j<3;j++){
        if(!g17_read(0x1c2e,&ctrl))continue;
        if(ctrl>1 || !wifi52_off())return -1;
        if(wifi52_set(0)&&wifi52_off())return live?1:2;
    }
    return -1;
}
