from pathlib import Path
import difflib
W=Path(__file__).resolve().parent
for n in ('keys34.c','mtkloader.c'):
 old=s=(W/n).read_text()
 if n=='keys34.c':
  a=s.index('/* Exactly one bounded');b=s.index('static void key34(',a);s=s[:a]+(W/'vibr44.h').read_text()+s[b:];s=s.replace('Only VIBR enable is touched if the inherited voltage is correct.', 'VIBR uses the board selector only for a bounded pulse.').replace('2: one guarded key pulse.', '2: up to six regulated pulses.')
 else:
  s=s.replace('GOLD43','GOLD44').replace('#include "gpu19.h"','#include "gpu19.h"\n#include "power44.h"');k='    int gold23_gpu=0;' if '    int gold23_gpu=0;' in s else '\tint gold23_gpu=0;';assert s.count(k)==1;s=s.replace(k,'''#if defined(GOLD44_ISOLATED) && GOLD44_ISOLATED
    if(sampled && g18_rail_ok() && gold_elapsed()<60){
        if(!board44()){out("G44 state changed; returning to Android\\n");plog_flush();reset_board();}
    }else out("G44 rail or time guard refused setup\\n");
#endif
'''+k)
 assert old!=s;Path(n).write_text(s);(W/(n+'.patch')).write_text(''.join(difflib.unified_diff(old.splitlines(True),s.splitlines(True))))
