from pathlib import Path
import difflib
W=Path(__file__).resolve().parent
for n in ('keys34.c','mtkloader.c','inject_sb.c'):
 old=s=(W/n).read_text()
 def sub(a,b):
  global s
  assert s.count(a)==1,a
  s=s.replace(a,b)
 if n=='keys34.c':
  sub('((sel>>8)&15)!=11 || old!=0','(sel!=0x900 && sel!=0xb00) || old!=0')
  sub('((sel>>8)&15)==11 && en==0','(sel==0x900 || sel==0xb00) && en==0')
  sub('if(on)delay(12000);','if(on)delay(20000);')
  sub('G37 VIBR pulse on=%u off=%u",on?1u:0u,off?1u:0u','G39 VIBR sel=%x on=%u off=%u",sel,on?1u:0u,off?1u:0u')
  sub('    if(!wait_wrap(0))return false;\n    wrap_cmd(0x884','    if(val>1 || !wait_wrap(0))return false;\n    wrap_cmd(0x884')
 elif n=='mtkloader.c':s=s.replace('GOLD38','GOLD39')
 else:
  sub('__attribute__((constructor))', (W/'ci39.h').read_text()+'\n__attribute__((constructor))')
  sub('load_tweaks();\n\tslide = (uintptr_t)_dyld_get_shared_cache_range(&length) - CACHE_BASE;','load_tweaks();\n\tslide = (uintptr_t)_dyld_get_shared_cache_range(&length) - CACHE_BASE;\n    install39();')
 assert s!=old;Path(n).write_text(s);(W/(n+'.patch')).write_text(''.join(difflib.unified_diff(old.splitlines(True),s.splitlines(True))))
