/* Loader -> /chosen -> XNU -> Preferences. Only anonymous aggregates. */
#define G58_MAGIC 0x38574647u
struct gold58_report {
    unsigned magic,stage,reason,seq,txcpu,txdma,rx0,rx1,irq,glo,rxlen,event,layout,channels,total;
    unsigned counts[14];int strongest[14];
};
static inline int valid58(const struct gold58_report *r){
    if(r->magic!=G58_MAGIC||r->stage>10||r->reason>32||r->channels>14||r->total>64)return 0;
    unsigned sum=0;
    for(unsigned i=0;i<14;i++){
        if(r->counts[i]>64||r->strongest[i]>0||r->strongest[i]<-127)return 0;
        sum+=r->counts[i];
    }
    return sum==r->total && (r->stage==10 ? r->channels!=0 && !r->reason : !r->total && !r->channels);
}
