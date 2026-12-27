#!/bin/bash
set -euo pipefail
G=/home/builder/hakios/gold-hakios
W=$(cd "$(dirname "$0")" && pwd)
D=$(mktemp -d "$G/gold23.XXXXXXXX");echo "$D"
export XNU_SRC=$G/gold13.ElclDIss/xnu LIBTOOL=/home/builder/hakios/libtool-shim/libtool TMPDIR=/home/builder/hakios/tmp
F=$XNU_SRC/bsd/dev/redwood_gt9916.c; M=$XNU_SRC/bsd/dev/redwood_mali.c
cmp "$W/../gold15/redwood_gt9916.c" "$F"; cmp "$W/../gold16/redwood_mali.c" "$M"
cp "$F" "$D/orig.c";cp "$M" "$D/orig_mali.c"
trap 'cp "$D/orig.c" "$F";cp "$D/orig_mali.c" "$M"' EXIT
C=$XNU_SRC/iokit/Kernel/RedwoodMali.cpp
cmp "$C" "$W/RedwoodMali.cpp"; cp "$C" "$D/orig.cpp"
trap 'cp "$D/orig.c" "$F";cp "$D/orig_mali.c" "$M";cp "$D/orig.cpp" "$C"' EXIT
python3 "$W/gate.py" "$D"
cp "$W/ft.c" "$F"; cp "$D/redwood_mali.c" "$M";cp "$D/RedwoodMali.cpp" "$C"
cd "$G";bash ./xnu-build.sh -j2 SOURCE_DIR="$XNU_SRC" > "$D/build.log" 2>&1 || { cp "$D/build.log" "$W/build23.log"; exit 1; }
cp "$XNU_SRC/BUILD/obj/DEVELOPMENT_ARM64_BCM2837/mach.development.bcm2837" "$D/kernel"
python3 - "$D/kernel" <<'PY'
from pathlib import Path
import sys
b=Path(sys.argv[1]).read_bytes()
for n in (b'G23 XNU id=',b'G23 JS1 ok=',b'G15 FT3683G',b'GOLD13 resumed',b'_loader_stub_slot',b'_loader_return_timer'):assert n in b,n
print('kernel verified',len(b))
PY
