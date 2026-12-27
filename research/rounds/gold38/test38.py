from pathlib import Path
import sys,subprocess as sp
k=Path(sys.argv[1]);s=(k/'keys34.c').read_text();f=(k/'MiniIOMobileFramebuffer.cpp').read_text();src='''#include <stdio.h>
#include <assert.h>
#include <stdint.h>
#include <stdbool.h>
#include <string.h>
typedef unsigned long clock_sec_t;typedef unsigned clock_usec_t;
static unsigned bad,at,reads,level;static bool pulse37;static unsigned long now;
#define redwood_host_keep_add(...) ((void)0)
static bool sample_pmic(unsigned reg,unsigned *v){unsigned vals[]={0,0,0,1,1,58,0};reads++;if(bad)return false;if(reg==0x1fae)*v=0x900;else if(reg>=0x1d52)*v=0;else *v=vals[at++%7];return true;}
static void clock_get_calendar_microtime(clock_sec_t*t,clock_usec_t*us){*t=now;*us=0;}
static void clock_set_calendar_microtime(clock_sec_t t,unsigned us){now=t;}
static bool PE_parse_boot_argn(const char *n,int *v,unsigned size){*v=level;return true;}
'''+s[s.index('static bool leap38'):s.index('static void keythread34')]+'''static void probe(bool pm){
'''+s[s.index('    int requested=0;'):s.index('    prev=top;')]+'''}
int main(void){
 assert(utc38(2026,1,1,0,0,0)==1767225600ull);assert(utc38(2024,2,29,0,0,0)==1709164800ull);assert(!utc38(2025,2,29,0,0,0));assert(!utc38(2026,1,0,0,0,0));assert(!utc38(2025,0,1,0,0,0));assert(!utc38(1968,1,1,1,1,1));assert(!utc38(2026,1,1,24,0,0));
 probe(true);assert(!reads&&!pulse37);level=1;probe(false);assert(!reads&&!pulse37);probe(true);assert(reads==3&&!pulse37);level=2;probe(true);assert(!pulse37);bad=1;setclock38();assert(!now);bad=0;setclock38();assert(now==1767225600ull);now=1800000000;setclock38();assert(now==1800000000);
}''';Path('test38.c').write_text(src);sp.run(['gcc','-O2','-fsanitize=undefined','-fno-sanitize-recover=all','test38.c','-o','test38'],check=True);sp.run(['./test38'],check=True)
assert 'job->changes[row+1]' in f and 'job.pixels=(const uint8_t*)shadow38' in f
print('PASS RTC leap day, invalid fields, failed read, existing clock, PMIC mismatch, off and read-only modes')
