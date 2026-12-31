/* Single edge per debounced press. Require a stable release after power-on,
 * invalid reads, or a chord. A held key never extends the deadline. */
static int quiet53(int selection){return selection!=3;}
struct menu48 {uint64_t last;int sel,raw,count,armed;};
static int step48(struct menu48 *s,int key,uint64_t now,uint64_t hz){
 if(now-s->last>=60*hz)return 0;
 if(key<0 || (key&(key-1))){s->armed=0;s->count=0;return -1;}
 if(s->raw!=key){s->raw=key;s->count=0;}
 if(s->count<5)s->count++;
 if(s->count<5)return -1;
 if(!key){s->armed=1;return -1;}
 if(!s->armed)return -1;
 s->armed=0;s->last=now;
 if(key==4)return s->sel;
 s->sel=(s->sel+(key==1?3:1))%4;return -1;
}
static int shanghai48(int h,int m,int s){
 if((unsigned)h>=24 || (unsigned)m>=60 || (unsigned)s>=60)return -1;
 return ((h+8)%24)*3600+m*60+s;
}
static int ntc48(unsigned adc){
 static const unsigned ohm[]={195652,148171,113347,87559,68237,53650,42506,33892,27219,22021,17926,14674,12081,10000,8315,6948,5834,4917,4161,3535,3014};
 unsigned mv=(adc*4500+2048)/4096;
 if(!adc || adc>4095 || mv>=2800)return 999;
 unsigned r=24000*mv/(2800-mv);if(r>ohm[0])return 999;
 for(int i=1;i<21;i++)if(r>=ohm[i]){
  unsigned span=ohm[i-1]-ohm[i];return -40+(i-1)*5+(int)((5*(ohm[i-1]-r)+span/2)/span);
 }
 return 999;
}
static unsigned mode48(unsigned old,int sel){return (old&~15u)|(sel==1?2u:3u);}
