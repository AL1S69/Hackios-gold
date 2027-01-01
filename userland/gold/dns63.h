/* www.apple.com IN A, independent of getaddrinfo. Never install reply addresses. */
static const unsigned char question63[]={3,'w','w','w',5,'a','p','p','l','e',3,'c','o','m',0,0,1,0,1};
static unsigned word63(const unsigned char *p){return ((unsigned)p[0]<<8)|p[1];}
static int reply63(const unsigned char *p,unsigned n,unsigned id){
    unsigned at=12;
    if(n<12+sizeof(question63)||word63(p)!=id||(p[2]&0xfa)!=0x80||word63(p+4)!=1)return -1;
    for(unsigned i=0;i<sizeof(question63);i++){
        unsigned ch=p[at++];if(ch>='A'&&ch<='Z')ch+=32;
        if(ch!=question63[i])return -1;
    }
    if(p[3]&15)return 1000+(p[3]&15);
    for(unsigned records=word63(p+6);records;records--){
        for(;;){
            if(at>=n)return -1;
            unsigned k=p[at++];if(!k)break;
            if((k&192)==192){if(at>=n||(((k&63)<<8)|p[at])>=at-1)return -1;at++;break;}
            if(k>63||k>n-at)return -1;
            at+=k;
        }
        if(n-at<10)return -1;
        unsigned type=word63(p+at),cls=word63(p+at+2),len=word63(p+at+8);at+=10;
        if(len>n-at)return -1;
        if(type==1&&cls==1&&len==4)return 0;
        at+=len;
    }
    return 1016;
}
