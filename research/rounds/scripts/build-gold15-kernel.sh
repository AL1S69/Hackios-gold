#!/bin/bash
set -euo pipefail
G=/home/builder/hakios/gold-hakios
W=$(cd "$(dirname "$0")/../gold15" && pwd)
D=$(mktemp -d "$G/gold15.XXXXXXXX");echo "$D"
export XNU_SRC=$G/gold13.ElclDIss/xnu LIBTOOL=/home/builder/hakios/libtool-shim/libtool TMPDIR=/home/builder/hakios/tmp
F=$XNU_SRC/bsd/dev/redwood_gt9916.c
cmp "$W/redwood_gt9916.c" "$F"
cp "$F" "$D/orig.c"
trap 'cp "$D/orig.c" "$F"' EXIT
python3 - "$F" "$W/ft15.h" "$D" <<'PY'
from pathlib import Path
import sys,difflib
f,h,d=map(Path,sys.argv[1:]);s=f.read_text();old=s
s=s.replace('void\nredwood_gt9916_init(void)',h.read_text()+'\nvoid\nredwood_gt9916_init(void)')
s=s.replace('|| which != 4)', '|| (which != 4 && which != 5))').replace('kernel_thread_start(goodix_thread,','kernel_thread_start(which == 5 ? ft_thread : goodix_thread,')
assert 'which == 5 ? ft_thread' in s and 'static void ft_thread' in s
(d/'ft.c').write_text(s);(h.parent/'driver.patch').write_text(''.join(difflib.unified_diff(old.splitlines(True),s.splitlines(True))));f.write_text(s)
PY
cd "$G"
bash ./xnu-build.sh -j2 SOURCE_DIR="$XNU_SRC" > "$D/build.log" 2>&1 || { cp "$D/build.log" "$W/build15.log"; exit 1; }
cp "$XNU_SRC/BUILD/obj/DEVELOPMENT_ARM64_BCM2837/mach.development.bcm2837" "$D/kernel"
python3 - "$D/kernel" <<'PY'
from pathlib import Path
import sys
b=Path(sys.argv[1]).read_bytes()
for n in (b'G15 FT3683G',b'GOLD13 resumed',b'G15 polls=',b'_loader_stub_slot',b'_loader_return_timer'):assert n in b,n
print('kernel verified',len(b))
PY
