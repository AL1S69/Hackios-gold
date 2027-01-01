/* Strictly match the www.apple.com question and bounded CNAME chain.
 * Results are transient and are used only for an en0 TCP connection test. */
#include <string.h>
static int name65(const unsigned char *p,unsigned n,unsigned *cursor,unsigned char *out){
    unsigned at=*cursor,w=0,finish=0,limit=n;
    for(unsigned hops=0;hops<128 && at<limit;hops++){
        unsigned k=p[at++];
        if(!k){out[w]=0;*cursor=finish?finish:at;return 1;}
        if((k&192)==192){
            if(at>=limit)return 0;
            unsigned next=((k&63)<<8)|p[at];if(next<12||next>=at-1)return 0;
            if(!finish)finish=at+1;
            limit=at-1;at=next;continue;
        }
        if(k>63||k>limit-at||w+1+k>254)return 0;
        out[w++]=(unsigned char)k;
        while(k--){unsigned ch=p[at++];if(!ch)return 0;out[w++]=(ch>='A'&&ch<='Z')?ch+32:ch;}
    }
    return 0;
}
static int public65(const unsigned char *a){
    return a[0]&&a[0]!=10&&a[0]!=127&&a[0]<224&&!(a[0]==169&&a[1]==254)&&
        !(a[0]==172&&a[1]>=16&&a[1]<=31)&&!(a[0]==192&&a[1]==168)&&!(a[0]==100&&(a[1]&192)==64);
}
static int addresses65(const unsigned char *p,unsigned n,unsigned id,unsigned char out[2][4]){
    if(reply63(p,n,id)||word63(p+6)>64)return 0;
    unsigned char wanted[256]={0},name[256];memcpy(wanted,question63,sizeof(question63)-4);
    for(unsigned depth=0;depth<10;depth++){
        unsigned at=12+sizeof question63,count=0,alias=0,end=0;
        for(unsigned i=0;i<word63(p+6);i++){
            if(!name65(p,n,&at,name)||n-at<10)return 0;
            unsigned type=word63(p+at),cls=word63(p+at+2),len=word63(p+at+8);at+=10;
            if(len>n-at)return 0;
            if(cls==1&&!strcmp((char*)name,(char*)wanted)){
                if(type==5){alias=at;end=at+len;}
                if(type==1&&len==4&&count<2&&public65(p+at))memcpy(out[count++],p+at,4);
            }
            at+=len;
        }
        if(count)return alias?0:(int)count;
        if(!alias||!name65(p,n,&alias,wanted)||alias!=end)return 0;
    }
    return 0;
}
