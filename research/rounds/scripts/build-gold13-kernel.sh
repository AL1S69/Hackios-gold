#!/bin/bash
set -euo pipefail
G=/home/builder/hakios/gold-hakios
W=$(cd "$(dirname "$0")/.." && pwd)
D=${1:-$(mktemp -d "$G/gold13.XXXXXXXX")}
[[ "$D" == "$G"/gold13.* && "$(realpath "$D")" == "$D" ]]
echo "$D"
export XNU_SRC=$D/xnu LIBTOOL=/home/builder/hakios/libtool-shim/libtool TMPDIR=/home/builder/hakios/tmp
if [[ $# == 0 ]]; then
cp -a --reflink=auto "$G/xnu-src-gold/xnu-8796.121.2" "$XNU_SRC"
fi
F=$XNU_SRC/iokit/Kernel/MiniIOMobileFramebuffer.cpp
cp "$G/xnu-src-gold/xnu-8796.121.2/iokit/Kernel/MiniIOMobileFramebuffer.cpp" "$F"
cmp "$W/gold11/MiniIOMobileFramebuffer.cpp" "$F"
python3 "$W/scripts/gold13-fb.py" "$F"
diff -u "$W/gold11/MiniIOMobileFramebuffer.cpp" "$F" > "$W/gold11/gold13-fb.patch" || test $? = 1
python3 "$W/scripts/test-gold13.py" "$F"
cd "$G"
bash ./xnu-build.sh -j2 SOURCE_DIR="$XNU_SRC" > "$D/build.log" 2>&1 || { cp "$D/build.log" "$W/gold11/gold13-build.log"; exit 1; }
cp "$XNU_SRC/BUILD/obj/DEVELOPMENT_ARM64_BCM2837/mach.development.bcm2837" "$D/kernel"
python3 - "$D/kernel" <<'PY'
import sys,pathlib
b=pathlib.Path(sys.argv[1]).read_bytes()
for x in [b'GOLD13 resumed',b'GOLD13 wake',b'_loader_stub_slot',b'_loader_return_timer',b'gold_hold',b'gold_wake']:
 assert x in b,x
print('XNU check OK',len(b))
PY
