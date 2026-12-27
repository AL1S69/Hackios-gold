from pathlib import Path
import sys,difflib
w=Path(sys.argv[1])
def patch(name,changes):
 p=Path(name);s=old=p.read_text();assert s==(w/name).read_text()
 for key,val in changes:
  assert s.count(key)==1,key
  s=s.replace(key,val)
 p.write_text(s);(w/(name+'.patch')).write_text(''.join(difflib.unified_diff(old.splitlines(True),s.splitlines(True))))
patch('mtkloader.c',[('SYSTEM_PA + 20480','SYSTEM_PA + 28672'),('GOLD20 G57 standalone JM test','GOLD21 G57 offscreen RGBA8 test'),('GOLD20 watcher','GOLD21 watcher'),('G20 end;','G21 end;')])
patch('job20.h',[
 ('one 4K non-executable data page','three 4K non-executable data pages'),
 ('if(n==1536+256)return (J20_PA+16384)', 'if(n>=1792 && n<=1794)return (J20_PA+16384+(n-1792)*4096ull)'),('40)-20480','40)-28672'),
 ('static int j20_tables(void)','static void f21_prepare(volatile uint32_t *);\nstatic int j20_tables(void)'),
 ('    J20_SYNC();\n    for(unsigned i=0;i<2048;i++)if(pt','    f21_prepare(job);\n    J20_SYNC();\n    for(unsigned i=0;i<2048;i++)if(pt'),
 ('static int j20_reset(void)','#include "frag21.h"\nstatic int j20_reset(void)'),
 ('    if(!j20_reset() || !j20_slots_idle()',r'''    if(ok) {
        ok=f21_render(way,job);
        out(ok?"G21 PASS JS0 RGBA8 1024 pixels, 4 tiles, guards intact\n":"G21 FAIL fragment or verification\n");plog_flush();
    }
    if(!j20_reset() || !j20_slots_idle()''')])
s=(w.parent/'gold20/test20.c').read_text().replace('mem[2560]','mem[3584]').replace('mode<=12','mode<=18').replace('||mode==11));','||mode==11||mode>=13));').replace('PASS 13 mock paths','PASS 19 mock paths including JS0 failure, guards, pixel errors and timeout').replace('if(j!=ix)assert(mem[level*512+j]==2);','if(level==3&&j>=256&&j<=258){assert((mem[level*512+j]&0xfffffff000ull)==SYSTEM_PA+0x4000+(j-256)*4096);}else if(j!=ix)assert(mem[level*512+j]==2);')
s=s.replace(' if(off!=0x18e0)return;', ''' if(off==0x1004)R(0x1000)&=~v;
 if(off==0x1860){
   assert(v==1 && R(0x1850)==5 && R(0x1858)==0x83300);
   R(off)=0;volatile uint32_t *p=(volatile uint32_t*)&mem[2048];
   unsigned addr=R(0x1840);assert(addr>=0x100100 && addr<=0x100400 && !(addr&255));
   volatile uint32_t *j=p+(addr-0x100000)/4;assert(j[4]==0x10012 && j[10]==addr+65);
   volatile uint32_t *fb=j+16,*rt=fb+32;
   assert(fb[4]==0x100c00 && fb[8]==0xf000f && fb[10]==0xf000f && rt[10]==128 && rt[1]==0x86880299);
   unsigned ix=(rt[8]-0x100000)/4;assert(ix>=1536 && ix+495<2560);
   if(mode==13)return;
   for(unsigned y=0;y<16;y++)for(unsigned x=0;x<16;x++)p[ix+32*y+x]=rt[12];
   j[0]=1;R(0x1000)=1;
   if(mode==14)p[ix]=0;
   if(mode==15)p[2560]=0;
   if(mode==16)R(0x1000)|=0x10000;
   if(mode==17)R(0x2000)=1;
   if(mode==18)j[0]=0;
   return;
 }
 if(off!=0x18e0)return;
 R(off)=0;''')
Path('test21.c').write_text(s)
