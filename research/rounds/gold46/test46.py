from pathlib import Path
s=Path(__file__).resolve().parent
k=(s/'haptic46.h').read_text()
# Model the finite atomic queue, cooldown, exhaustion, and reject branch—not a hardware test.
import subprocess
c='''#include <assert.h>
#include <stdio.h>
#include <stdint.h>
static unsigned char pending; static unsigned cool,hits; static int pulses; static int pulse37=1;
'''+k+'''\nint main(){for(int i=0;i<12;i++)haptic46_request();assert(pending==1);pending=0;cool=3;haptic46_request();assert(!pending);cool=0;hits=6;haptic46_request();assert(!pending);puts("PASS GOLD46 finite request gate");}'''
Path('/tmp/gold46test.c').write_text(c)
subprocess.run(['gcc','-O2','/tmp/gold46test.c','-o','/tmp/gold46test'],check=True)
subprocess.run(['/tmp/gold46test'],check=True)
