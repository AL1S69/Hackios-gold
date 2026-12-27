"""Incremental Darwin build. Use the existing Mesa graph, never change its objects."""
from pathlib import Path
import os,sys,subprocess as sp,shlex,hashlib,tempfile
G=Path('/home/builder/hakios/gold-hakios'); M=G/'xnu-deps/build/mesa'; B=M/'build-softpipe-panfrost';S=M/'mesa-25.0.7/src';D=Path(tempfile.mkdtemp(prefix='v9.',dir=G));print(D,flush=True)
os.chdir(B);os.environ['PATH']=str(G/'xnu-deps/host/bin')+':'+os.environ['PATH']
cmds=[shlex.split(c) for c in sp.check_output(['ninja','-t','commands','src/gallium/targets/osmesa/libOSMesa.8.dylib'],text=True).splitlines()]
objs=[]
for cmd in cmds:
 if '-c' not in cmd or '-o' not in cmd:continue
 target=cmd[cmd.index('-o')+1]
 screen=target.endswith('libpanfrost.a.p/pan_screen.c.o')
 if not screen and not ('-DPAN_ARCH=7' in cmd and ('/libpanfrost-v7.a.p/' in target or '/libpan-arch-v7.a.p/' in target)):continue
 dst=str(D/Path(target).name); objs.append(dst)
 for flag in ('-o','-MF','-MQ','-MT'):
  if flag in cmd:cmd[cmd.index(flag)+1]=dst+('.d' if flag=='-MF' else '')
 if screen:
  idx=next(i for i,c in enumerate(cmd) if c.endswith('/pan_screen.c'));p=Path(cmd[idx]);text=p.read_text();key='      panfrost_cmdstream_screen_init_v7(screen);';assert key in text
  text=text.replace(key,key+'\n   else if (dev->arch == 9)\n      panfrost_cmdstream_screen_init_v9(screen);',1)
  (D/'pan_screen.c').write_text(text);cmd[idx]=str(D/'pan_screen.c')
 else:cmd[cmd.index('-DPAN_ARCH=7')]='-DPAN_ARCH=9'
 print(Path(dst).name,flush=True);sp.run(cmd,check=True)
assert len(objs)==8,objs
link=cmds[-1]; assert '-install_name' in link
link[link.index('-install_name')+1]='/redwood/lib/libOSMesa.8.dylib'; link[link.index('-o')+1]=str(D/'unstripped.dylib');link[link.index('src/gallium/drivers/panfrost/libpanfrost.a'):link.index('src/gallium/drivers/panfrost/libpanfrost.a')]=objs
sp.run(link,check=True)
syms=sp.check_output(['llvm-nm',str(D/'unstripped.dylib')],text=True)
for v in (7,9):assert 'panfrost_cmdstream_screen_init_v'+str(v) in syms
p=D/'libOSMesa.8.dylib';sp.run(['llvm-strip','-x','-o',str(p),str(D/'unstripped.dylib')],check=True);b=p.read_bytes();assert all(x in b for x in [b'Mali-G57',b'softpipe',b'RedwoodMali']);print('PASS v7 + v9 + software',len(b),hashlib.sha256(b).hexdigest())
