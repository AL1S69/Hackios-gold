from pathlib import Path
import sys,subprocess,shlex,os,difflib,hashlib
W=Path(__file__).resolve().parent;D=Path(sys.argv[1]);G=Path('/home/builder/hakios/gold-hakios');V=G/'v9.4qwk5s7a';M=G/'xnu-deps/build/mesa';B=M/'build-softpipe-panfrost';os.chdir(B);os.environ['PATH']=str(G/'xnu-deps/host/bin')+':'+os.environ['PATH']
cmds=[shlex.split(c) for c in subprocess.check_output(['ninja','-t','commands','src/gallium/targets/osmesa/libOSMesa.8.dylib'],text=True).splitlines()]
cmd=next(c for c in cmds if '-DPAN_ARCH=7' in c and any(a.endswith('/pan_jm.c') for a in c));idx=next(i for i,c in enumerate(cmd) if c.endswith('/pan_jm.c'));old=s=Path(cmd[idx]).read_text();assert s==(W/'pan_jm.c').read_text()
s=s.replace('#include "pan_job.h"','''#include "pan_job.h"
#include <sys/types.h>
#include <sys/sysctl.h>
#include <stdio.h>
#include <stdlib.h>
static unsigned gold_seq;
static void gold_log(const char *msg) {
   if(getenv("GOLD25_TRACE") && gold_seq++<20)
      sysctlbyname("kern.redwood.host_keep",NULL,NULL,(void *)msg,strlen(msg));
}
''')
a='   batch->jm.jobs.frag = transfer.gpu;';assert s.count(a)==1
s=s.replace(a,a+'''
   if(getenv("GOLD25_TRACE")) {
      const uint32_t *f=batch->framebuffer.cpu, *j=transfer.cpu;
      char l[164]; snprintf(l,sizeof(l),"G25 FS tiler=%x:%08x bounds=%x/%x size=%x rt=%x",f[15],f[14],j[8],j[9],f[8],f[33]);gold_log(l);
   }''')
a='   jm_emit_malloc_vertex_job(batch, info, draw, secondary_shader, tiler.cpu);';assert s.count(a)==1
s=s.replace(a,a+'''
   if(getenv("GOLD25_TRACE")) {
      const uint32_t *j=tiler.cpu;char l[192];
      snprintf(l,sizeof(l),"G25 VS tiler=%x:%08x count=%u scissor=%x/%x vs=%x fs=%x varying=%x prim=%x",j[15],j[14],j[11],j[26],j[27],j[74],j[58],j[90],j[8]);gold_log(l);
   }''')
(D/'pan_jm.c').write_text(s);(W/'jm.patch').write_text(''.join(difflib.unified_diff(old.splitlines(True),s.splitlines(True))))
cmd[idx]=str(D/'pan_jm.c');cmd[cmd.index('-DPAN_ARCH=7')]='-DPAN_ARCH=9'
for flag in ('-o','-MF','-MQ','-MT'):
 if flag in cmd:cmd[cmd.index(flag)+1]=str(D/'pan_jm.c.o')+('.d' if flag=='-MF' else '')
subprocess.run(cmd,check=True)
objs=[str((D if p.name=='pan_jm.c.o' else V)/p.name) for p in V.glob('*.c.o')];assert len(objs)==8 and str(D/'pan_jm.c.o') in objs
link=cmds[-1];link[link.index('-install_name')+1]='/redwood/lib/libOSMesa.8.dylib';link[link.index('-o')+1]=str(D/'unstripped.dylib');i=link.index('src/gallium/drivers/panfrost/libpanfrost.a');link[i:i]=objs;subprocess.run(link,check=True)
p=D/'libOSMesa.8.dylib';subprocess.run(['llvm-strip','-x','-o',str(p),str(D/'unstripped.dylib')],check=True)
def syms(p):return {l.split()[-1] for l in subprocess.check_output(['llvm-nm','-gU',str(p)],text=True).splitlines() if l.strip()}
assert syms(V/p.name)==syms(p);print('PASS Mesa exports',len(syms(p)),hashlib.sha256(p.read_bytes()).hexdigest())
