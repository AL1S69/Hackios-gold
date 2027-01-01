/* Gold-only one-shot passive scan. No association and no network identifiers in logs. */
#define EMI57 0xb1000000u
#define DMA57 0xb2000000u
#define END57 (DMA57+0x600000u)
static unsigned le57(const uint8_t *p){return p[0]|(unsigned)p[1]<<8|(unsigned)p[2]<<16|(unsigned)p[3]<<24;}
static uint64_t le6457(const uint8_t *p){return le57(p)|((uint64_t)le57(p+4)<<32);}
static int overlap57(uint64_t a,uint64_t n){return n && (n>~(uint64_t)0-a || (a<END57 && a+n>EMI57));}
static int memory57(const uint8_t *p,unsigned len){
 if(!p||len<3096 || le57(p+3080)!=0x99999999u||le57(p+3084)!=2)return 0;
 unsigned n=le57(p),k=le57(p+3088);int free=0;
 if(!n||n>128||!k||k>128||len<3096+152*k)return 0;
 for(unsigned i=0;i<n;i++){
  const uint8_t *q=p+8+24*i;uint64_t a=le6457(q),size=le6457(q+8);
  if(!overlap57(a,size))continue;
  if(size>~(uint64_t)0-a||a>EMI57||a+size<END57||le6457(q+16)!=0)return 0;
  free++;
 }
 for(unsigned i=0;i<k;i++){
  const uint8_t *q=p+3096+i*152;if(overlap57(le6457(q),le6457(q+8)))return 0;
 }
 return free==1;
}
struct seen57 {uint8_t id[6];unsigned ch;int dbm;};
static struct seen57 hits57[64];static unsigned count57;
static void beacon_layout59(const uint8_t *p,unsigned n,unsigned prefix){
 if((prefix!=16&&prefix!=20)||n<prefix)return;
 unsigned len=p[0]+256u*p[1],type=p[2]+256u*p[3],g=(type>>9)&15;
 if(len>n||((type>>13)!=2&&(type&0xe00f)!=0xe001)||(p[6]&128)||(p[10]&0x3e))return;
 unsigned pos=prefix+((g&8)?16:0)+((g&1)?16:0)+((g&2)?8:0),vec=pos;
 pos+=((g&4)?24:0)+((p[6]&64)?2:0);if(len<pos+36)return;
 const uint8_t *f=p+pos;if(f[0]!=0x80||(f[1]&3)||(f[16]&1))return;
 unsigned nonzero=0;for(unsigned i=0;i<6;i++)nonzero|=f[16+i];if(!nonzero)return;
 unsigned ch=p[5]>241?p[5]-241u:p[5];int ssid=0;
 for(unsigned i=pos+36;i<len;){
  if(len-i<2)return;
  unsigned tag=p[i],z=p[i+1];i+=2;if(z>len-i)return;
  if(tag==0){if(z>32||ssid)return;ssid=1;}
  if(tag==3&&z==1)ch=p[i];
  i+=z;
 }
 if(!ssid||ch<1||ch>14)return;
 int dbm=(g&4)&&p[vec+12]<=220?(int)p[vec+12]/2-110:-127;
 unsigned i=0;while(i<count57&&memcmp_n(hits57[i].id,f+16,6))i++;
 if(i==64)return;
 if(i==count57){memcpy(hits57[i].id,f+16,6);hits57[i].ch=ch;hits57[i].dbm=dbm;count57++;}
 else if(dbm>hits57[i].dbm)hits57[i].dbm=dbm;
}
#define beacon57(p,n) beacon_layout59((p),(n),16)
static int done57(const uint8_t *p,unsigned len,unsigned seq){return len>=5&&p[0]==seq&&p[4]>0&&p[4]<=14;}
static void request57(uint8_t *scan,unsigned sequence){
 memset(scan,0,1188);scan[0]=(uint8_t)sequence;scan[2]=0; /* passive */
 scan[3]=1;scan[6]=2;scan[7]=1; /* no probes, DBDC disabled */
 scan[154]=120;scan[156]=0x88;scan[157]=0x13; /* 120 ms dwell, 5 s timeout */
 scan[158]=4;scan[159]=13;
 for(unsigned i=0;i<13;i++){scan[160+2*i]=1;scan[161+2*i]=i+1;}
 scan[828]=60; /* minimum dwell */
 memset(scan+1110,0xff,6); /* wildcard BSSID */
}
