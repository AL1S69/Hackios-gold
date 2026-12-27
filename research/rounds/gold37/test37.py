from pathlib import Path
import subprocess as sp,sys
W=Path(__file__).resolve().parent;D=Path(sys.argv[1]);f=(D/'MiniIOMobileFramebuffer.cpp').read_text();k=(D/'keys34.c').read_text();src='''#include <stdint.h>
#include <assert.h>
#include <stdbool.h>
'''+f[f.index('static inline uint32_t\nblend('):f.index('static inline int64_t\nsample_at')]+'''
static int enabled=0,writes=0,us=0,fail=0;static unsigned sel=0xb00;
static bool sample_pmic(unsigned r,unsigned *v){*v=r==0x1fae?sel:r==0x1d52?enabled:0;return !fail;}
static bool set37(unsigned v){assert(v<=1);writes++;enabled=v;return true;}
#define redwood_host_keep_add(...) ((void)0)
#define delay(x) (us+=(x))
static bool pulse37;
'''+k[k.index('static void vibr37('):k.index('static void key34(')]+'''
int main(void){
for(uint32_t i=0;i<1000000;i++){
 uint32_t a=i*0x1234567u,b=~(i*0x97531357u),w=i&255,expect=0;
 for(unsigned c=0;c<32;c+=8)expect|=((((a>>c)&255)*(256-w)+((b>>c)&255)*w)>>8)<<c;
 assert(blend(a,b,w)==expect);}
sel=0xc00;vibr37();assert(!writes);sel=0xb00;enabled=1;vibr37();assert(!writes);enabled=0;fail=1;vibr37();assert(!writes);fail=0;vibr37();assert(writes==2&&!enabled&&us==12000&&!pulse37);
}
''';Path('test37.c').write_text(src);sp.run(['gcc','-O2','-fsanitize=undefined','-fno-sanitize-recover=all','test37.c','-o','test37'],check=True);sp.run(['./test37'],check=True);print('PASS 1M RGBA mixes and simulated motor guards')
