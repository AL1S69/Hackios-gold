#!/bin/bash
set -euo pipefail
G=/home/builder/hakios/gold-hakios;W=$(cd "$(dirname "$0")" && pwd);D=$(mktemp -d "$G/gold32k.XXXXXXXX");echo "$D";cd "$D"
export XNU_SRC=$G/gold13.ElclDIss/xnu LIBTOOL=/home/builder/hakios/libtool-shim/libtool TMPDIR=/home/builder/hakios/tmp
B=$XNU_SRC/bsd/dev;C=$XNU_SRC/iokit/Kernel/RedwoodMali.cpp
cmp "$W/../gold15/redwood_gt9916.c" "$B/redwood_gt9916.c";cmp "$W/../gold16/redwood_mali.c" "$B/redwood_mali.c";cmp "$W/../gold23/RedwoodMali.cpp" "$C";cmp "$W/../gold27/redwood_ufs.c" "$B/redwood_ufs.c";cmp "$W/../gold27/redwood_emmc.c" "$B/redwood_emmc.c"
cp "$G/gold30.CIZW6LOE/redwood_mali.c" .
python3 - "$W" <<'PY'
from pathlib import Path
import sys,difflib
p=Path('redwood_mali.c');old=s=p.read_text()
def sub(a,b):
 global s
 assert s.count(a)==1,a
 s=s.replace(a,b)
sub('GPU_ADDRESS_FIRST   0x01000000ull','GPU_ADDRESS_FIRST   0x02000000ull')
sub('if (address + size > GPU_ADDRESS_END)', 'if (!size || address>=GPU_ADDRESS_END || size>GPU_ADDRESS_END-address)')
sub('PTE_SH_INNER        0ull','PTE_SH_INNER        ((3ull<<8) | (1ull<<11)) /* inner shareable, non-global */')
sub('0x88888888u);     /* every attribute: write-back, the GPU\'s own caches */','0x8888888fu);     /* index 0: cache-all, same G57 JM policy */')
sub('0x42000006u','0x420001c6u /* 55-48 input address bits; 4K, WB, RA */')
sub('if(!map_page(0x100000,kvtophys(test_page)))return;', 'if(!map_page(0x100000,kvtophys(test_page)))return;')
sub('as0_update(pt_top_phys,TRANSCFG_AARCH64_4K);','''as0_update(pt_top_phys,TRANSCFG_AARCH64_4K);
    redwood_host_keep_add("G32 AS cfg=%x attr=%x tiler=%x coh=%x/%x VA=02000000",rd(mali,AS0+AS_TRANSCFG_LO),rd(mali,AS0+AS_MEMATTR_LO),rd(mali,0xc),rd(mali,0x300),rd(mali,0x304));''')
sub('static uint32_t gl_said, gl_middle;', '''static uint32_t gl_said, gl_middle;
static uint32_t gold32_mode;
SYSCTL_UINT(_kern_redwood, OID_AUTO, gold32_mode, CTLFLAG_RW | CTLFLAG_LOCKED, &gold32_mode, 0, "verified probe mode");''')
sub('return gl_said>=1005 && gl_said<=1090 && gl_middle!=0 && !gMaliFailed;', 'return gold32_mode<=3 && gl_said>=1005 && gl_said<=1090 && gl_middle!=0 && !gMaliFailed;')
p.write_text(s);(Path(sys.argv[1])/'kernel.patch').write_text(''.join(difflib.unified_diff(old.splitlines(True),s.splitlines(True))))
PY
mkdir orig;cp "$B"/redwood_{gt9916,mali,ufs,emmc}.c "$C" orig/
trap 'cp "$D"/orig/*.c "$B/";cp "$D/orig/RedwoodMali.cpp" "$C"' EXIT
cp "$W/../gold23/ft.c" "$B/redwood_gt9916.c";cp redwood_mali.c "$B/";cp "$W/../gold27/RedwoodMali.cpp" "$C";cp "$G/gold27sd.nZy1RA4V"/redwood_{ufs,emmc}.c "$B/"
cd "$G";bash ./xnu-build.sh -j2 SOURCE_DIR="$XNU_SRC" > "$D/build.log" 2>&1 || { cp "$D/build.log" "$W/build32.log";exit 1; }
cp "$XNU_SRC/BUILD/obj/DEVELOPMENT_ARM64_BCM2837/mach.development.bcm2837" "$D/kernel"
python3 - "$D/kernel" <<'PY'
from pathlib import Path
import sys
b=Path(sys.argv[1]).read_bytes()
for n in (b'G32 AS cfg=',b'gold32_mode',b'G30 SC before=',b'G24 triangle closed',b'G23 JS1 ok=',b'G15 FT3683G',b'GOLD13 resumed',b'_loader_stub_slot',b'_loader_return_timer'):assert n in b,n
print('kernel verified',len(b))
PY
