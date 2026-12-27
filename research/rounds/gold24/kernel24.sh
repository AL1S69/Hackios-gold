#!/bin/bash
set -euo pipefail
G=/home/builder/hakios/gold-hakios
W=$(cd "$(dirname "$0")" && pwd)
D=$(mktemp -d "$G/gold24.XXXXXXXX");echo "$D"
export XNU_SRC=$G/gold13.ElclDIss/xnu LIBTOOL=/home/builder/hakios/libtool-shim/libtool TMPDIR=/home/builder/hakios/tmp
F=$XNU_SRC/bsd/dev/redwood_gt9916.c; M=$XNU_SRC/bsd/dev/redwood_mali.c; C=$XNU_SRC/iokit/Kernel/RedwoodMali.cpp
cmp "$W/../gold15/redwood_gt9916.c" "$F";cmp "$W/../gold16/redwood_mali.c" "$M";cmp "$W/../gold23/RedwoodMali.cpp" "$C"
cp "$F" "$D/orig.c";cp "$M" "$D/orig_mali.c";cp "$C" "$D/orig.cpp"
trap 'cp "$D/orig.c" "$F";cp "$D/orig_mali.c" "$M";cp "$D/orig.cpp" "$C"' EXIT
cd "$D";cp "$W/redwood_mali.c" "$W/RedwoodMali.cpp" .
python3 - <<'PY'
from pathlib import Path
p=Path('RedwoodMali.cpp');s=p.read_text();a='r.submit.jc = seq;';assert s.count(a)==1
s=s.replace(a,'''/* On G57 JM a userspace readback must not overtake the fragment chain.
         * Worker completion does not require this client's IOLock. */
        if (!seq || !redwood_mali_wait(seq, 1500000000ull) || gold23_gate==2) {
            fFailed++; gold23_gate=2; ret=kIOReturnError;
            if(fFailed==1)redwood_host_keep_add("G24 submit incomplete role=%d",fRole);
        }
        __asm__ volatile("dsb sy" ::: "memory");
        r.submit.jc = seq;''').replace('G23 triangle closed','G24 triangle closed')
p.write_text(s)
p=Path('redwood_mali.c');s=p.read_text();a='gl_said==1026 && gl_middle==0x47323350';assert s.count(a)==1
s=s.replace(a,'gl_said>=1005 && gl_said<=1090 && gl_middle!=0').replace('G23 retired JS','G24 retired JS').replace('G23 failed JS','G24 failed JS')
p.write_text(s)
PY
for name in redwood_mali.c RedwoodMali.cpp;do diff -u "$W/$name" "$name" > "$W/$name.patch" || test $? = 1;done
cp "$W/../gold23/ft.c" "$F";cp redwood_mali.c "$M";cp RedwoodMali.cpp "$C"
cd "$G";bash ./xnu-build.sh -j2 SOURCE_DIR="$XNU_SRC" > "$D/build.log" 2>&1 || { cp "$D/build.log" "$W/build24.log"; exit 1; }
cp "$XNU_SRC/BUILD/obj/DEVELOPMENT_ARM64_BCM2837/mach.development.bcm2837" "$D/kernel"
python3 - "$D/kernel" <<'PY'
from pathlib import Path
import sys
b=Path(sys.argv[1]).read_bytes()
for n in (b'G24 submit incomplete',b'G24 triangle closed',b'G24 retired JS',b'G23 JS1 ok=',b'G15 FT3683G',b'GOLD13 resumed',b'_loader_stub_slot',b'_loader_return_timer'):assert n in b,n
print('kernel verified',len(b))
PY
