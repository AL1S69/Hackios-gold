"""Exercise the actual diagnostic branches using a mock panel and event queue."""
from pathlib import Path
import subprocess,sys,tempfile
s=Path(sys.argv[1]).read_text()
def part(a,b):
 i=s.index(a);return s[i:s.index(b,i)]
code=r'''
#include <stdint.h>
#include <cassert>
#include <cstring>
#include <cstdio>
using thread_call_param_t=void*;
using thread_call_t=int;
#define IOLog(...) ((void)0)
#define NSEC_PER_SEC 1000000000
unsigned goldHold=1,goldWake=1,arms,events;
#define REDWOOD_BUTTON_DOWN 4
#define REDWOOD_BUTTON_UP 5
#define REDWOOD_BUTTON_LOCK 1
void redwood_touch_post(int t,int f,int,int){assert(t==4+events%2 && f==1);events++;}
void IOSleep(int ms){assert(ms==80);}
void clock_interval_to_deadline(int t,int,uint64_t *d){assert(t==5);*d=t;}
void thread_call_enter_delayed(int,uint64_t){arms++;}
void proc_selfname(char *p,size_t){strcpy(p,"backboardd");}
struct Args{int scalarInputCount=1;};
'''+part('static uint32_t goldState','/*\n * Boot-arg fbfit=1')+'''
void power(uint64_t v){Args a;Args *args=&a;const uint64_t *in=&v;
'''+part('if ((goldHold || goldWake) && args->scalarInputCount','\n\t\treturn kIOReturnSuccess;')+'''
}
void blank(){'''+part('if (goldClear) {\n\t\t__atomic_store_n','\n\tif (fFlip)').replace('if (goldClear)','if (true)')+'''}
void resume(){'''+part('if ((goldHold || goldWake) && __atomic_exchange_n','\n\t\t\tif (layer == 0)')+'''}
void reset(){goldState=goldUsed=goldBlank=arms=events=0;goldCall=1;}
int main(){
 reset();blank();power(0);assert(!arms);
 reset();power(1);blank();assert(!arms);power(0);blank();assert(arms==1);goldWakeOnce(nullptr,nullptr);assert(events==2);resume();power(1);power(0);blank();assert(arms==1);
 reset();power(1);power(0);assert(!arms);blank();assert(arms==1);resume();goldWakeOnce(nullptr,nullptr);assert(!events);
 reset();power(1);blank();power(0);power(1);goldWakeOnce(nullptr,nullptr);assert(!events);
 reset();goldCall=0;power(1);blank();power(0);assert(!arms);
 puts("PASS: no prior ON, clear/off order, repeated clear, single wake, frame/ON cancellation, no callback");}
'''
with tempfile.TemporaryDirectory() as tmp:
 exe=Path(tmp)/'test'; src=exe.with_suffix('.cpp');src.write_text(code);subprocess.run(['clang++','-std=c++17',str(src),'-o',str(exe)],check=True);subprocess.run([str(exe)],check=True)
