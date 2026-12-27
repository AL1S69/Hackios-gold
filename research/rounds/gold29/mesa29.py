from pathlib import Path
import os,sys,subprocess as sp,shlex,hashlib,tempfile,difflib
W=Path(__file__).resolve().parent;G=Path('/home/builder/hakios/gold-hakios');B=G/'xnu-deps/build/mesa/build-softpipe-panfrost';D=Path(tempfile.mkdtemp(prefix='gold29.',dir=G));print(D,flush=True);os.chdir(B);os.environ['PATH']=str(G/'xnu-deps/host/bin')+':'+os.environ['PATH']
cmds=[shlex.split(c) for c in sp.check_output(['ninja','-t','commands','src/gallium/targets/osmesa/libOSMesa.8.dylib'],text=True).splitlines()]
cmd=next(c for c in cmds if '-c' in c and any(a.endswith('/panfrost/pan_screen.c') for a in c));idx=next(i for i,c in enumerate(cmd) if c.endswith('/pan_screen.c'));V=G/'v9.4qwk5s7a';old=(V/'pan_screen.c').read_text();s=old.replace('   return &screen->base;', '   if(dev->arch==9 && getenv("GOLD25_TRACE"))gold_screen=&screen->base;\n   return &screen->base;');assert s.count('gold_screen=')==1
key='#include "pan_screen.h"';assert key in s;s=s.replace(key,key+'\n#include "quad.h"');(D/'pan_screen.c').write_text(s);(W/'screen.patch').write_text(''.join(difflib.unified_diff(old.splitlines(True),s.splitlines(True))))
cmd[idx]=str(D/'pan_screen.c');cmd.append('-I'+str(W));
for flag in ('-o','-MF','-MQ','-MT'):
 if flag in cmd:cmd[cmd.index(flag)+1]=str(D/'pan_screen.c.o')+('.d' if flag=='-MF' else '')
sp.run(cmd,check=True);objs=[str(D/p.name if p.name=='pan_screen.c.o' else G/'gold27pack.u85qired'/p.name if p.name=='pan_jm.c.o' else p) for p in V.glob('*.c.o')];assert len(objs)==8
link=cmds[-1];link[link.index('-install_name')+1]='/redwood/lib/libOSMesa.8.dylib';link[link.index('-o')+1]=str(D/'unstripped.dylib');i=link.index('src/gallium/drivers/panfrost/libpanfrost.a');link[i:i]=[str(G/'gold26.mr4lulud/pan_fence.c.o'),*objs];sp.run(link,check=True)
p=D/'libOSMesa.8.dylib';sp.run(['llvm-strip','-x','-o',str(p),str(D/'unstripped.dylib')],check=True)
def syms(p):return {l.split()[-1] for l in sp.check_output(['llvm-nm','-gU',str(p)],text=True).splitlines() if l.strip()}
assert syms(p)==syms(G/'gold28.DGWkGnLJ/root/lib/libOSMesa.8.dylib')|{'_gold29_quad'};print('Mesa PASS',len(syms(p)),hashlib.sha256(p.read_bytes()).hexdigest())
