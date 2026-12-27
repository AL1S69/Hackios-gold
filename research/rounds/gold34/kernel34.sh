#!/bin/bash
set -euo pipefail
G=/home/builder/hakios/gold-hakios; W=$(cd "$(dirname "$0")" && pwd);D=$(mktemp -d "$G/gold34k.XXXXXXXX");echo "$D";cd "$D"
export XNU_SRC=$G/gold13.ElclDIss/xnu LIBTOOL=/home/builder/hakios/libtool-shim/libtool TMPDIR=/home/builder/hakios/tmp
B=$XNU_SRC/bsd/dev;C=$XNU_SRC/iokit/Kernel
cmp "$W/../gold15/redwood_gt9916.c" "$B/redwood_gt9916.c";cmp "$W/../gold16/redwood_mali.c" "$B/redwood_mali.c";cmp "$W/../gold23/RedwoodMali.cpp" "$C/RedwoodMali.cpp";cmp "$W/../gold27/redwood_ufs.c" "$B/redwood_ufs.c";cmp "$W/../gold27/redwood_emmc.c" "$B/redwood_emmc.c";cmp "$W/redwood_xaga_keys.c" "$B/redwood_xaga_keys.c";cmp "$W/MiniIOMobileFramebuffer.cpp" "$C/MiniIOMobileFramebuffer.cpp"
python3 - "$W" <<'PY'
from pathlib import Path
import sys,difflib
w=Path(sys.argv[1]);
for name in ('ft.c','MiniIOMobileFramebuffer.cpp'):
 old=s=(w/name).read_text()
 if name=='ft.c':
  s=s.replace('IOSleep(6);','IOSleep(ft_last.active?4:5);').replace('ft_last.active || t%8==0','ft_last.active || t%4==0').replace('++miss>=20','++miss>=26')
 else:
  s=s.replace('extern void redwood_touch_post','extern void redwood_host_keep_add(const char *,...) __printflike(1,2);\nextern void redwood_touch_post')
  key='\t\tif (measured < 8) {';assert s.count(key)==1
  s=s.replace(key,'''        static unsigned g34reports;
        if (fStatFrames && nanos && g34reports++<80) {
            redwood_host_keep_add("G34 frames=%u ms=%u fps10=%u draw_us=%u wait_gpu_us=%u late=%u dropped=%u workers=%u",
                fStatFrames,(unsigned)(nanos/1000000ull),(unsigned)(fStatFrames*10000000000ull/nanos),
                (unsigned)(drawing/fStatFrames/1000),(unsigned)(waiting/fStatFrames/1000),fStatSwapsLate,fStatLost,fThreads);
        }
'''+key)
 assert old!=s;Path(name).write_text(s);(w/(name+'.patch')).write_text(''.join(difflib.unified_diff(old.splitlines(True),s.splitlines(True))))
PY
mkdir orig;cp "$B"/redwood_{gt9916,mali,ufs,emmc,xaga_keys}.c "$C"/{RedwoodMali,MiniIOMobileFramebuffer}.cpp orig/
trap 'cp "$D"/orig/*.c "$B/";cp "$D"/orig/*.cpp "$C/"' EXIT
cp ft.c "$B/redwood_gt9916.c"; cp "$W/keys34.c" "$B/redwood_xaga_keys.c"; cp "$G/gold32k.nAvUhNJ2/redwood_mali.c" "$B/";cp "$W/../gold27/RedwoodMali.cpp" "$C";cp MiniIOMobileFramebuffer.cpp "$C/";cp "$G/gold27sd.nZy1RA4V"/redwood_{ufs,emmc}.c "$B/"
cd "$G";bash ./xnu-build.sh -j2 SOURCE_DIR="$XNU_SRC" > "$D/build.log" 2>&1 || { cp "$D/build.log" "$W/build34.log";exit 1; }
cp "$XNU_SRC/BUILD/obj/DEVELOPMENT_ARM64_BCM2837/mach.development.bcm2837" "$D/kernel"
python3 - "$D/kernel" <<'PY'
from pathlib import Path
import sys
b=Path(sys.argv[1]).read_bytes()
for n in (b'G34 frames=',b'G34 keys PMIC=',b'G34 key=',b'G32 AS cfg=',b'gold32_mode',b'G30 SC before=',b'G24 triangle closed',b'G23 JS1 ok=',b'G15 FT3683G',b'GOLD13 resumed',b'_loader_stub_slot',b'_loader_return_timer'):assert n in b,n
print('kernel verified',len(b))
PY
