from pathlib import Path
import os,sys,subprocess as sp,shlex,hashlib,difflib
W=Path(__file__).resolve().parent;G=Path('/home/builder/hakios/gold-hakios');B=G/'xnu-deps/build/mesa/build-softpipe-panfrost'; D=Path(sys.argv[1]);os.chdir(B);os.environ['PATH']=str(G/'xnu-deps/host/bin')+':'+os.environ['PATH']
old=s=(W/'pan_jm.c').read_text()
def change(a,b):
 global s
 assert s.count(a)==1,a
 s=s.replace(a,b)
change('static unsigned gold_seq;', '''/* Probe process only, one GL context, never enabled by the compositor. */
static struct panfrost_batch *g27_batch;
static volatile const uint32_t *g27_ctx,*g27_heap,*g27_vertex,*g27_fragment;
static unsigned gold_seq;''')
change('gold_seq++<20','gold_seq++<40')
change('uint64_t heap = t.gpu;', '''uint64_t heap = t.gpu;
   if(getenv("GOLD25_TRACE")){g27_batch=batch;g27_heap=t.cpu;g27_ctx=NULL;g27_vertex=NULL;g27_fragment=NULL;}''')
change('t = pan_pool_alloc_desc(&batch->pool.base, TILER_CONTEXT);','''t = pan_pool_alloc_desc(&batch->pool.base, TILER_CONTEXT);
   if(getenv("GOLD25_TRACE"))g27_ctx=t.cpu;''')
change('const uint32_t *j=tiler.cpu;char l[192];','const uint32_t *j=tiler.cpu;g27_vertex=j;char l[192];')
change('const uint32_t *f=batch->framebuffer.cpu, *j=transfer.cpu;', 'const uint32_t *f=batch->framebuffer.cpu, *j=transfer.cpu;g27_fragment=j;')
change('   free(bo_handles);','''   if(!ret && getenv("GOLD25_TRACE") && batch==g27_batch && g27_ctx && g27_heap && g27_vertex) {
      char note[186];
      snprintf(note,sizeof(note),"G27 post %s vstat=%x fstat=%x poly=%x:%08x mask=%x heap=%x/%x/%x",
         (reqs&PANFROST_JD_REQ_FS)?"FS":"VS",g27_vertex[0],g27_fragment?g27_fragment[0]:0,
         g27_ctx[1],g27_ctx[0],g27_ctx[2],g27_heap[2],g27_heap[4],g27_heap[6]);gold_log(note);
   }
   free(bo_handles);''')
change('done:\n   if (has_tiler)','done:\n   if(getenv("GOLD25_TRACE") && g27_batch==batch){g27_batch=NULL;g27_heap=g27_ctx=g27_vertex=g27_fragment=NULL;}\n   if (has_tiler)')
(D/'pan_jm.c').write_text(s);(W/'mesa.patch').write_text(''.join(difflib.unified_diff(old.splitlines(True),s.splitlines(True))))
cmds=[shlex.split(c) for c in sp.check_output(['ninja','-t','commands','src/gallium/targets/osmesa/libOSMesa.8.dylib'],text=True).splitlines()]
cmd=next(c for c in cmds if '-DPAN_ARCH=7' in c and any(a.endswith('/pan_jm.c') for a in c));idx=next(i for i,c in enumerate(cmd) if c.endswith('/pan_jm.c'));cmd[idx]=str(D/'pan_jm.c');cmd[cmd.index('-DPAN_ARCH=7')]='-DPAN_ARCH=9'
for flag in ('-o','-MF','-MQ','-MT'):
 if flag in cmd:cmd[cmd.index(flag)+1]=str(D/'pan_jm.c.o')+('.d' if flag=='-MF' else '')
sp.run(cmd,check=True);objs=[str(D/p.name if p.name=='pan_jm.c.o' else p) for p in (G/'v9.4qwk5s7a').glob('*.c.o')];assert len(objs)==8
link=cmds[-1];link[link.index('-install_name')+1]='/redwood/lib/libOSMesa.8.dylib';link[link.index('-o')+1]=str(D/'unstripped.dylib');i=link.index('src/gallium/drivers/panfrost/libpanfrost.a');link[i:i]=[str(G/'gold26.mr4lulud/pan_fence.c.o'),*objs];sp.run(link,check=True)
p=D/'root/lib/libOSMesa.8.dylib';sp.run(['llvm-strip','-x','-o',str(p),str(D/'unstripped.dylib')],check=True)
def syms(p):return {l.split()[-1] for l in sp.check_output(['llvm-nm','-gU',str(p)],text=True).splitlines() if l.strip()}
assert syms(p)==syms(G/'gold26.mr4lulud'/p.name);print('Mesa PASS',len(syms(p)),hashlib.sha256(p.read_bytes()).hexdigest())
