from pathlib import Path
import os,subprocess as sp,shlex,hashlib,difflib
W=Path(__file__).resolve().parent;G=Path('/home/builder/hakios/gold-hakios');B=G/'xnu-deps/build/mesa/build-softpipe-panfrost';D=Path.cwd();T=G/'gold32.Foln3T1r';os.chdir(B);os.environ['PATH']=str(G/'xnu-deps/host/bin')+':'+os.environ['PATH']
cmds=[shlex.split(c) for c in sp.check_output(['ninja','-t','commands','src/gallium/targets/osmesa/libOSMesa.8.dylib'],text=True).splitlines()]
extra=[]
for name in ['pan_device.c','redwood_drm.c']:
 cmd=next(c for c in cmds if '-c' in c and any(a.endswith('/'+name) for a in c));idx=next(i for i,c in enumerate(cmd) if c.endswith('/'+name));p=Path(cmd[idx]);s=old=p.read_text();assert old==(W/name).read_text()
 def sub(a,b):
  global s
  assert s.count(a)==1,a
  s=s.replace(a,b)
 if name=='pan_device.c':
  sub('dev, 128 * 1024 * 1024, PAN_BO_INVISIBLE | PAN_BO_GROWABLE, "Tiler heap"','dev, (dev->kmod.props.gpu_prod_id == 0x9093 ? 32 : 128) * 1024 * 1024, PAN_BO_INVISIBLE | PAN_BO_GROWABLE, "Tiler heap"')
 else:
  sub('#define PARKED_BYTES (32ull << 20)','#define PARKED_BYTES (4ull << 20)');sub('#define PARKED_NS 2000000000ull','#define PARKED_NS 250000000ull')
  sub('if (parked_count == PARKED) {','''if (made_size[handle] > PARKED_BYTES) {
        pthread_mutex_unlock(&parked_lock);
        return false;
    }
    while (parked_count && parked_bytes + made_size[handle] > PARKED_BYTES) parked_drop(0);
    if (parked_count == PARKED) {''')
 (W/(name+'.patch')).write_text(''.join(difflib.unified_diff(old.splitlines(True),s.splitlines(True))));(D/name).write_text(s);cmd[idx]=str(D/name);cmd.append('-I'+str(p.parent.resolve()));obj=str(D/(name+'.o'));extra.append(obj)
 for flag in ('-o','-MF','-MQ','-MT'):
  if flag in cmd:cmd[cmd.index(flag)+1]=obj+('.d' if flag=='-MF' else '')
 sp.run(cmd,check=True)
objs=[str(T/p.name if p.name=='pan_jm.c.o' else G/'gold29.5vm9a_cp'/p.name if p.name=='pan_screen.c.o' else p) for p in (G/'v9.4qwk5s7a').glob('*.c.o')];assert len(objs)==8
link=cmds[-1];link[link.index('-install_name')+1]='/redwood/lib/libOSMesa.8.dylib';link[link.index('-o')+1]=str(D/'unstripped.dylib');i=link.index('src/gallium/drivers/panfrost/libpanfrost.a');link[i:i]=[*extra,str(G/'gold26.mr4lulud/pan_fence.c.o'),*objs];sp.run(link,check=True)
p=D/'root/lib/libOSMesa.8.dylib';sp.run(['llvm-strip','-x','-o',str(p),str(D/'unstripped.dylib')],check=True)
def syms(p):return {l.split()[-1] for l in sp.check_output(['llvm-nm','-gU',str(p)],text=True).splitlines() if l.strip()}
assert syms(p)==syms(T/'root/lib/libOSMesa.8.dylib');print('Mesa PASS',len(syms(p)),hashlib.sha256(p.read_bytes()).hexdigest())
PY=None
