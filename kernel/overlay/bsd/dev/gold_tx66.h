/* CONNAC data buffers remain owned by firmware until its MSDU report.
 * PDMA DIDX releases a descriptor, not the referenced payload. */
#define G66_TOKENS 256u
#define G66_POOL 0xb0000u
#define G66_END (G66_POOL+G66_TOKENS*4096u)
struct tx66_pool {unsigned next,busy,returned,stale,bad,blocked,timeouts,version;unsigned char used[G66_TOKENS];};
static int reserve66(struct tx66_pool *t){
    for(unsigned j=0;j<G66_TOKENS;j++){
        unsigned i=(t->next+j)%G66_TOKENS;
        if(!t->used[i]){t->used[i]=1;t->busy++;t->next=(i+1)%G66_TOKENS;return (int)i;}
    }return -1;
}
static int report66(struct tx66_pool *t,const unsigned char *p,unsigned n){
    if(n<8 || (p[3]>>5)!=6)return 0;
    unsigned size=p[0]+256u*p[1],ver=p[6]&7,count=p[2]&127;
    if(ver==3)count=p[2]+256u*(p[3]&3);
    if(size>n||size<8||ver>3||count>G66_TOKENS){t->bad++;return 1;}
    unsigned stride=ver?4:2,done=0;unsigned short tokens[G66_TOKENS];
    for(unsigned i=8;i+stride<=size&&done<count;i+=stride){
        if(ver==3&&(p[i+3]&128))continue;
        unsigned pos=i+(ver==3?2:0),id=p[pos]+256u*p[pos+1];
        tokens[done++]=(unsigned short)(ver>=2?id&32767:id);
    }
    if(done!=count){t->bad++;return 1;}
    t->version=ver;
    for(unsigned j=0;j<count;j++){
        unsigned i=tokens[j]-WF_TOKEN_BASE;
        if(i>=G66_TOKENS||!t->used[i]){t->stale++;continue;}
        t->used[i]=0;t->busy--;t->returned++;
    }return 1;
}
