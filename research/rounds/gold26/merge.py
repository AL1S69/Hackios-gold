"""Keep Gold's JM v9 and Xaga DRM bridge. Port the Zircon Darwin fence snapshot from
MeowIce/ios4zircon 437fc19ea557a5e62511293b2d9fc999ee4ee893 patch 0007, not its CSF firmware."""
from pathlib import Path
import os,shlex,subprocess as sp,hashlib,difflib,tempfile
W=Path(__file__).resolve().parent;G=Path('/home/builder/hakios/gold-hakios');B=G/'xnu-deps/build/mesa/build-softpipe-panfrost';D=Path(tempfile.mkdtemp(prefix='gold26.',dir=G));print(D,flush=True);os.chdir(B);os.environ['PATH']=str(G/'xnu-deps/host/bin')+':'+os.environ['PATH']
assert (W/'redwood_drm.c').read_bytes()==(W.parent/'persist/xaga-redwood_drm.c').read_bytes()
cmds=[shlex.split(c) for c in sp.check_output(['ninja','-t','commands','src/gallium/targets/osmesa/libOSMesa.8.dylib'],text=True).splitlines()]
cmd=next(c for c in cmds if '-c' in c and any(a.endswith('/panfrost/pan_fence.c') for a in c));idx=next(i for i,c in enumerate(cmd) if c.endswith('/pan_fence.c'));old=Path(cmd[idx]).read_text();assert old==(W/'pan_fence.c').read_text()
patch=(W.parent/'gold23/0007-panthor-userland-probe.patch').read_text().splitlines();snippet='\n'.join(line[2:] for line in patch[1581:1599] if line.startswith('++'));assert 'drmSyncobjTransfer' in snippet and 'return snapshot;' in snippet and '#endif' in snippet
snippet=snippet.replace('dev->arch >= 10','dev->arch == 9 && dev->kmod.props.gpu_prod_id == 0x9093').replace('completed CSF point','completed G57 JM sequence (Zircon Darwin adaptation)')
key='   /* Snapshot the last rendering out fence.';assert old.count(key)==1;s=old.replace(key,snippet+'\n'+key);(D/'pan_fence.c').write_text(s);(W/'fence.patch').write_text(''.join(difflib.unified_diff(old.splitlines(True),s.splitlines(True))))
cmd[idx]=str(D/'pan_fence.c');obj=str(D/'pan_fence.c.o')
for flag in ['-o','-MF','-MT','-MQ']:
 if flag in cmd:cmd[cmd.index(flag)+1]=obj+('.d' if flag=='-MF' else '')
sp.run(cmd,check=True);objs=[str(G/'gold25.3yci0cg3'/p.name if p.name=='pan_jm.c.o' else p) for p in (G/'v9.4qwk5s7a').glob('*.c.o')];assert len(objs)==8
link=cmds[-1];link[link.index('-install_name')+1]='/redwood/lib/libOSMesa.8.dylib'; link[link.index('-o')+1]=str(D/'unstripped.dylib');i=link.index('src/gallium/drivers/panfrost/libpanfrost.a');link[i:i]=[obj,*objs];sp.run(link,check=True)
p=D/'libOSMesa.8.dylib';sp.run(['llvm-strip','-x','-o',str(p),str(D/'unstripped.dylib')],check=True)
def syms(p):return {l.split()[-1] for l in sp.check_output(['llvm-nm','-gU',str(p)],text=True).splitlines() if l.strip()}
assert syms(p)==syms(G/'gold25.3yci0cg3'/p.name);print('PASS',len(syms(p)),hashlib.sha256(p.read_bytes()).hexdigest())
for name in ['gl_test.c','inject.c']:
 old=(W/name).read_text();assert 'linear,noafbc,nocrc' in old;s=old.replace('linear,noafbc,nocrc','linear,nocache,noafbc,nocrc');(D/name).write_text(s);(W/(name+'.patch')).write_text(''.join(difflib.unified_diff(old.splitlines(True),s.splitlines(True))))
