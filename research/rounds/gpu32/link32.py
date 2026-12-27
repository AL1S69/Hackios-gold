from pathlib import Path
import os,sys,subprocess as sp,shlex,hashlib,difflib
W=Path(__file__).resolve().parent;G=Path('/home/builder/hakios/gold-hakios');B=G/'xnu-deps/build/mesa/build-softpipe-panfrost'; D=Path.cwd();os.chdir(B);os.environ['PATH']=str(G/'xnu-deps/host/bin')+':'+os.environ['PATH']
cmds=[shlex.split(c) for c in sp.check_output(['ninja','-t','commands','src/gallium/targets/osmesa/libOSMesa.8.dylib'],text=True).splitlines()]
cmd=next(c for c in cmds if '-DPAN_ARCH=7' in c and any(a.endswith('/pan_jm.c') for a in c));idx=next(i for i,c in enumerate(cmd) if c.endswith('/pan_jm.c'));cmd[idx]=str(D/'pan_jm.c');cmd[cmd.index('-DPAN_ARCH=7')]='-DPAN_ARCH=9'
for flag in ('-o','-MF','-MQ','-MT'):
 if flag in cmd:cmd[cmd.index(flag)+1]=str(D/'pan_jm.c.o')+('.d' if flag=='-MF' else '')
sp.run(cmd,check=True);objs=[str(D/p.name if p.name=='pan_jm.c.o' else G/'gold29.5vm9a_cp'/p.name if p.name=='pan_screen.c.o' else p) for p in (G/'v9.4qwk5s7a').glob('*.c.o')];assert len(objs)==8
link=cmds[-1];link[link.index('-install_name')+1]='/redwood/lib/libOSMesa.8.dylib';link[link.index('-o')+1]=str(D/'unstripped.dylib');i=link.index('src/gallium/drivers/panfrost/libpanfrost.a');link[i:i]=[str(G/'gold26.mr4lulud/pan_fence.c.o'),*objs];sp.run(link,check=True)
p=D/'root/lib/libOSMesa.8.dylib';sp.run(['llvm-strip','-x','-o',str(p),str(D/'unstripped.dylib')],check=True)
def syms(p):return {l.split()[-1] for l in sp.check_output(['llvm-nm','-gU',str(p)],text=True).splitlines() if l.strip()}
assert syms(p)==syms(G/'gold29.5vm9a_cp'/p.name);print('Mesa PASS',len(syms(p)),hashlib.sha256(p.read_bytes()).hexdigest())
