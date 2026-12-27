#!/bin/bash
set -euo pipefail
G=/home/builder/hakios/gold-hakios;W=$(cd "$(dirname "$0")" && pwd);T=$G/gold44k.RLYM1ux6
D=$(mktemp -d "$G/gold46k.XXXXXXXX");echo "$D";cd "$D"
export XNU_SRC=$G/gold13.ElclDIss/xnu LIBTOOL=/home/builder/hakios/libtool-shim/libtool TMPDIR=/home/builder/hakios/tmp
B=$XNU_SRC/bsd/dev;C=$XNU_SRC/iokit/Kernel
cmp "$W/keys46.c" "$T/keys34.c" || true
cp "$T"/{ft.c,redwood_emmc.c,redwood_audio.c,MiniIOMobileFramebuffer.cpp,redwood_xaga_battery.c,redwood_battery.c,redwood_backlight.c} .
ls -l "$W/keys34.c" "$W/keys34.c.patch"
mkdir orig;cp "$B"/redwood_{gt9916,mali,ufs,emmc,xaga_keys,xaga_battery,battery,backlight,audio}.c "$C"/{RedwoodMali,MiniIOMobileFramebuffer}.cpp orig/
trap 'cp "$D"/orig/*.c "$B/";cp "$D"/orig/*.cpp "$C/"' EXIT
cp "$W/keys34.c" "$B/redwood_xaga_keys.c";cp "$T"/redwood_{audio,backlight}.c "$B/";cp ft.c "$B/redwood_gt9916.c";cp redwood_{xaga_battery,battery}.c "$B/";cp "$G/gold32k.nAvUhNJ2/redwood_mali.c" "$B/";cp "$W/../gold23/RedwoodMali.cpp" "$C";cp MiniIOMobileFramebuffer.cpp "$C/";cp "$G/gold27sd.nZy1RA4V"/redwood_{ufs,emmc}.c "$B/"
cd "$G";bash ./xnu-build.sh -j2 SOURCE_DIR="$XNU_SRC" > "$D/build.log" 2>&1 || { cp "$D/build.log" "$W/build46.log";exit 1; }
cp "$XNU_SRC/BUILD/obj/DEVELOPMENT_ARM64_BCM2837/mach.development.bcm2837" "$D/kernel"
python3 - "$D/kernel" <<'PY'
from pathlib import Path
import sys
b=Path(sys.argv[1]).read_bytes();assert b'G46 haptic device ready' in b and b'G46 haptic pending -> PMIF' in b and b'G44 motor #' in b and b'G42 queue n=' in b
print('kernel verified',len(b))
PY
