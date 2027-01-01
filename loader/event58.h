/* A response is accepted only for the command actually sent. Learn the
 * RXD length from an echoed ROM address, never from an arbitrary beacon. */
static int event_offset58(const uint8_t *f,unsigned n,unsigned eid,unsigned seq,
                          unsigned hdr,unsigned echo,unsigned known){
    for(unsigned d=16;d<=20;d+=4){
        if(known && d!=known)continue;
        if(n<d+hdr||f[d+4]!=eid||(eid!=13 && f[d+5]!=(uint8_t)seq))continue;
        if(!known && !echo)continue;
        if(echo && (n<d+hdr+8 || le57(f+d+hdr)!=echo))continue;
        return (int)d;
    }
    return -1;
}
static int version58(unsigned i,unsigned v){
    /* Gold E1: hw=0, factory=A; TOP_FVR only defines the low byte. */
    return i==0 ? (v&0xfffu)==0xa00 : i==1 && (v&255)==0;
}
