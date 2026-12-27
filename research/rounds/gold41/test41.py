from pathlib import Path
import subprocess as sp,sys
K=Path(sys.argv[1]);s=(K/'keys34.c').read_text();f=(K/'MiniIOMobileFramebuffer.cpp').read_text();a=s[s.index('static vm_offset_t spm41'):s.index('static void setup41')];b=s[s.index('static void vibr37'):s.index('static void key34')];src='''#include <stdint.h>
#include <stdbool.h>
#include <assert.h>
#include <stdarg.h>
#include <stdio.h>
typedef uintptr_t vm_offset_t;
static unsigned sel,en,mon,failed,us,writes,hits41,cool41;static bool pulse37;
static void redwood_host_keep_add(const char*fmt,...){(void)fmt;}
static bool sample_pmic(unsigned r,unsigned *v){*v=r==0x1fae?sel:r==0x1d56?mon:en;return !failed;}
static bool set37(unsigned n){assert(n<=1);writes++;en=n;return true;}
static void delay(unsigned n){us+=n;}
'''+a+b+'''
int main(void){static uint32_t mem[1024],dsi[1024];probe41(0);spm41=(uintptr_t)mem;diag41=true;dsi41=1;probe41(1);mem[0x16c/4]=1<<21;probe41(2);mem[0x170/4]=1<<21;probe41(3);dsi41=(uintptr_t)dsi;mem[0x354/4]=13;dsi[0x2c/4]=2400;dsi[0x28/4]=828;probe41(4);for(sel=0;sel<65536;sel++){writes=us=0;vibr37();if(sel==0x900||sel==0xb00){assert(writes==2&&us==20000&&!en);}else assert(!writes);}sel=0x900;en=1;writes=0;vibr37();assert(!writes&&!pulse37);en=0;mon=1;vibr37();assert(!writes);mon=0;failed=1;vibr37();assert(!writes);failed=0;hits41=11;vibr37();assert(!pulse37&&hits41==12&&cool41==50&&!en);}
''';Path('probe.c').write_text(src);sp.run(['gcc','-O1','-fsanitize=undefined','-fno-sanitize-recover=all','probe.c','-o','probe'],check=True);sp.run(['./probe'],check=True)
body=f[f.index('static inline uint32_t\nblend('):f.index('/* A helper of the scaling')].replace('IOMobileFramebuffer::drawRows','drawRows');src='''#include <stdint.h>
#include <string.h>
#include <assert.h>
static uint8_t *fBase;static uint32_t fPanelHeight=2400,fPanelWidth=1080,fRowBytes=4352,fColumn[1080],fDiffPixels,fDiffLeft,fDiffRight,fDiffTop,fDiffBottom;static uint16_t fColumnWeight[1080];static bool fDiff=false;
'''+body+'''
static uint8_t fast[2400*4352];static uint32_t row[750],pix[1624][750];
int main(){RowJob j={};j.pixels=(uint8_t*)pix;j.stride=3000;j.sw=750;j.sh=1624;j.px1=j.cx1=1080;j.py1=2400;j.filter=true;
for(int x=0;x<1080;x++){int v=sample_at(x,750,1080);fColumn[x]=v>>8;fColumnWeight[x]=v&255;}
for(int y=0;y<1624;y++)for(int x=0;x<750;x++)pix[y][x]=x<300?0xFF334455:(x*193u+y)*73431u;
fBase=fast;for(int i=0;i<5;i++)drawRows(&j,i*480,(i+1)*480,row);
for(int y=0;y<2400;y++){unsigned yy=sample_at(y,1624,2400),r=yy>>8,w=yy&255;for(int x=0;x<1080;x++){unsigned c=fColumn[x],u=fColumnWeight[x],d=c+(u!=0);uint32_t a=blend(pix[r][c],pix[r+(w!=0)][c],w),b=blend(pix[r][d],pix[r+(w!=0)][d],w);assert(((uint32_t*)(fast+y*4352))[x]==blend(a,b,u));}}}
''';Path('frame.cpp').write_text(src);sp.run(['g++','-O2','-fsanitize=undefined','-fno-sanitize-recover=all','frame.cpp','-o','frame'],check=True);sp.run(['./frame'],check=True);print('PASS display 2592000 pixels, power guards and vibration limits')
