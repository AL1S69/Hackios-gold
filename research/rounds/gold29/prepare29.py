from pathlib import Path
import difflib
W=Path(__file__).resolve().parent
for n in ['gl_test.c','var_store.c','mtkloader.c']:
 p=Path(n);old=s=p.read_text();assert old==(W/n).read_text()
 def sub(a,b):
  global s
  assert s.count(a)==1,a
  s=s.replace(a,b)
 if n=='gl_test.c':
  sub('#include "vertex28.h"','#include "vertex28.h"\nextern int gold29_quad(void);')
  sub('if(!pass && width==128 && height==128)probe28();','''if(!pass && width==128 && height==128){
            probe28();glFinish();
            int direct=gold29_quad();
            snprintf(line,sizeof(line),"G29 direct passes=%d/2; GLES remains required",direct);note25(line);
        }''')
 elif n=='var_store.c':
  sub('int ok = save_once();','''gv_note(asked?"G29 VAR final save begin":"G29 VAR periodic save begin");
            int ok = save_once();''')
  sub('ok = claim() && save();\n\trelease();\n\tclose(fd);','''gv_note("G29 VAR open ok");
    ok=claim();
    if(ok){gv_note("G29 VAR claimed");ok=save();release();}else gv_note("G29 VAR claim refused");
    close(fd);''')
  sub('best = newest(&old);','gv_note("G29 VAR reading headers");\n    best = newest(&old);\n    gv_note("G29 VAR headers read");')
  sub('stream_start(slot, 0);','gv_note("G29 VAR inactive header invalidated");\n    stream_start(slot, 0);')
  sub('if (!pack_tree("") || !out_flush(1)) {','gv_note("G29 VAR pack start");\n    if (!pack_tree("") || !out_flush(1)) {')
  sub('memcpy(h.magic, HEAD_MAGIC, sizeof(h.magic));','gv_note("G29 VAR payload written");\n    memcpy(h.magic, HEAD_MAGIC, sizeof(h.magic));')
  sub('int asked = 0;', 'int asked = 0;unsigned ticks=0;')
  sub('printf("var_store: watching:', 'gv_note("G29 VAR registered");\n    printf("var_store: watching:')
  sub('int state = VAR_SAVE_NONE;', 'int state = VAR_SAVE_NONE;\n        if(ticks==0 || ticks==100 || ticks==600)gv_note("G29 VAR heartbeat");')
  sub('if (asked || (seconds > 0 && (uint64_t)tv.tv_sec - last >= (uint64_t)seconds)) {','if (asked || (seconds > 0 && (ticks >= (unsigned)seconds*10 || ((uint64_t)tv.tv_sec>=last && (uint64_t)tv.tv_sec-last >= (uint64_t)seconds)))) {\n            ticks=0;')
  sub('usleep(100000);','if(usleep(100000)==0)ticks++;else if(errno!=4){gv_note("G29 VAR sleep error");return 0;}')
 else:s=s.replace('GOLD28','GOLD29')
 p.write_text(s);(W/(n+'.patch')).write_text(''.join(difflib.unified_diff(old.splitlines(True),s.splitlines(True))))
