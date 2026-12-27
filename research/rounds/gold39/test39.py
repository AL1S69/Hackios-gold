from pathlib import Path
import subprocess as sp,sys,plistlib
s=(Path(sys.argv[1])/'keys34.c').read_text();body=s[s.index('static void vibr37'):s.index('static void key34')];src='''#include <stdbool.h>
#include <assert.h>
static unsigned sel,en,mon,failed,us,writes;static bool pulse37;
#define redwood_host_keep_add(...) ((void)0)
static bool sample_pmic(unsigned r,unsigned *v){*v=r==0x1fae?sel:r==0x1d56?mon:en;return !failed;}
static bool set37(unsigned n){assert(n<=1);writes++;en=n;return true;}
static void delay(unsigned n){us+=n;}
'''+body+'''int main(){for(sel=0;sel<65536;sel++){writes=us=0;vibr37();if(sel==0x900||sel==0xb00){assert(writes==2 && us==20000 && en==0);}else assert(!writes);}sel=0x900;en=1;writes=0;vibr37();assert(!writes);en=0;mon=1;vibr37();assert(!writes);mon=0;failed=1;vibr37();assert(!writes);}''';Path('test.c').write_text(src);sp.run(['gcc','-O2','test.c','-o','test'],check=True);sp.run(['./test'],check=True);q=plistlib.loads(Path('root/share/gold-zh.plist').read_bytes());assert len(q)==28 and sum(len(t) for d in q.values() for t in d.values())==3669;print('PASS VIBR selector scan, read failure, busy, 3669 strings')
