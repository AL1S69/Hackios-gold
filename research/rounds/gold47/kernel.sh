#!/bin/bash
set -euo pipefail
G=/home/builder/hakios/gold-hakios; W=$(cd "$(dirname "$0")" && pwd);D=$(mktemp -d "$G/gold47k.XXXXXXXX");echo "$D";cd "$D"
export XNU_SRC=$G/gold13.ElclDIss/xnu LIBTOOL=/home/builder/hakios/libtool-shim/libtool TMPDIR=/home/builder/hakios/tmp
B=$XNU_SRC/bsd/dev;C=$XNU_SRC/iokit/Kernel
cmp "$W/../gold15/redwood_gt9916.c" "$B/redwood_gt9916.c";cmp "$W/../gold16/redwood_mali.c" "$B/redwood_mali.c";cmp "$W/../gold23/RedwoodMali.cpp" "$C/RedwoodMali.cpp";cmp "$W/../gold27/redwood_ufs.c" "$B/redwood_ufs.c";cmp "$W/../gold27/redwood_emmc.c" "$B/redwood_emmc.c";cmp "$W/../gold34/redwood_xaga_keys.c" "$B/redwood_xaga_keys.c";cmp "$W/../gold34/MiniIOMobileFramebuffer.cpp" "$C/MiniIOMobileFramebuffer.cpp"
T=$G/gold42k.vyOnVQZl
cmp "$W/../gold35/redwood_battery.c" "$B/redwood_battery.c";cmp "$W/../gold35/redwood_xaga_battery.c" "$B/redwood_xaga_battery.c"
cmp "$W/../gold44/redwood_emmc.c" "$T/redwood_emmc.c";cmp "$W/../gold37/redwood_audio.c" "$B/redwood_audio.c";cmp "$W/../gold37/redwood_backlight.c" "$B/redwood_backlight.c"
cmp "$W/../gold44/redwood_audio.c" "$T/redwood_audio.c";cmp "$W/../gold44/MiniIOMobileFramebuffer.cpp" "$T/MiniIOMobileFramebuffer.cpp"
cmp "$W/../gold46/keys44orig.c" "$G/gold44k.RLYM1ux6/keys34.c"
cmp "$W/../gold44/inject_sb.c" "$T/inject_sb.c"
python3 "$W/prepare.py"
cp "$T"/redwood_{emmc,audio}.c "$T"/MiniIOMobileFramebuffer.cpp .
cp "$T"/ft.c "$T"/redwood_{xaga_battery,battery,backlight}.c .
mkdir orig;cp "$B"/redwood_{gt9916,mali,ufs,emmc,xaga_keys,xaga_battery,battery,backlight,audio}.c "$C"/{RedwoodMali,MiniIOMobileFramebuffer}.cpp orig/
trap 'cp "$D"/orig/*.c "$B/";cp "$D"/orig/*.cpp "$C/"' EXIT
cp redwood_{audio,backlight}.c "$B/";cp ft.c "$B/redwood_gt9916.c"; cp redwood_{xaga_battery,battery}.c "$B/";cp keys34.c "$B/redwood_xaga_keys.c"; cp "$G/gold32k.nAvUhNJ2/redwood_mali.c" "$B/";cp "$W/../gold27/RedwoodMali.cpp" "$C";cp MiniIOMobileFramebuffer.cpp "$C/";cp "$G/gold27sd.nZy1RA4V"/redwood_ufs.c redwood_emmc.c "$B/"
cd "$G";bash ./xnu-build.sh -j2 SOURCE_DIR="$XNU_SRC" > "$D/build.log" 2>&1 || { cp "$D/build.log" "$W/build47.log";exit 1; }
cp "$XNU_SRC/BUILD/obj/DEVELOPMENT_ARM64_BCM2837/mach.development.bcm2837" "$D/kernel"
python3 - "$D/kernel" <<'PY'
from pathlib import Path
import sys
b=Path(sys.argv[1]).read_bytes()
for n in (b'G42 PCM offered=',b'G42 domains',b'G42 N17',b'G41 codec ok=',b'G41 power t=',b'G41 sd reads=',b'G42 queue n=',b'G41 DSI mode=',b'G38 RTC epoch=',b'G42 slot=',b'G38 frame gaps',b'G36 sd0 p2 verified',b'G36 sd0 requests=',b'sd_root=1',b'G37 frames=',b'G37 output PCM',b'G47 motor node=',b'G47 long press -> PMIF',b'G44 motor #',b'G37 gold: skip',b'G35 battery present=',b'G34 keys PMIC=',b'G34 key=',b'G32 AS cfg=',b'gold32_mode',b'G30 SC before=',b'G24 triangle closed',b'G23 JS1 ok=',b'G15 FT3683G',b'GOLD13 resumed',b'_loader_stub_slot',b'_loader_return_timer'):assert n in b,n
assert b'G27 SD header slot=' not in b and b'GOLDSD06 session' not in b
print('kernel verified',len(b))
PY
