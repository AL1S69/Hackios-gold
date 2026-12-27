#!/bin/bash
set -euo pipefail
G=/home/builder/hakios/gold-hakios
W=$(cd "$(dirname "$0")" && pwd)
D=$(mktemp -d "$G/gold27.XXXXXXXX");echo "$D"
export XNU_SRC=$G/gold13.ElclDIss/xnu LIBTOOL=/home/builder/hakios/libtool-shim/libtool TMPDIR=/home/builder/hakios/tmp
F=$XNU_SRC/bsd/dev/redwood_gt9916.c; M=$XNU_SRC/bsd/dev/redwood_mali.c; C=$XNU_SRC/iokit/Kernel/RedwoodMali.cpp
cmp "$W/../gold15/redwood_gt9916.c" "$F";cmp "$W/../gold16/redwood_mali.c" "$M";cmp "$W/../gold23/RedwoodMali.cpp" "$C"
cp "$F" "$D/orig.c";cp "$M" "$D/orig_mali.c";cp "$C" "$D/orig.cpp"
trap 'cp "$D/orig.c" "$F";cp "$D/orig_mali.c" "$M";cp "$D/orig.cpp" "$C"' EXIT
cd "$D";cp "$W/redwood_mali.c" "$W/RedwoodMali.cpp" .
python3 - <<'PY'
from pathlib import Path
p=Path('redwood_mali.c');s=p.read_text()
def sub(a,b):
 global s
 assert s.count(a)==1,a
 s=s.replace(a,b)
sub('static void mali_up(void)', '''/* MT6833 r32p1 tNAx: IDVS_GROUP_SIZE and JOBCHAIN_DISAMBIGUATION.
 * No TLS hash override for this model. Refuse unknown nondefault settings. */
static uint32_t gold_chain[2];
static bool gold_config(void)
{
    if (gpu_id!=0x90930010 || rd(mali,GPU_ID)!=gpu_id)return false;
    uint32_t jm=rd(mali,0xf00),sc=rd(mali,0xf04),tc=rd(mali,0xf08);
    if(jm==~0u || sc==~0u || tc==~0u)return false;
    uint32_t group=(jm>>16)&63;
    redwood_host_keep_add("G27 config JM=%x SC=%x TC=%x IDVS=%u",jm,sc,tc,group);
    if(group && group!=15)return false;
    if(!group)wr(mali,0xf00,jm|(15u<<16));
    uint32_t now=rd(mali,0xf00);
    redwood_host_keep_add("G27 JM readback=%x",now);
    gold_chain[0]=gold_chain[1]=0;
    return now==(jm|(15u<<16));
}
static void mali_up(void)''')
sub('wr(mali,GPU_INT_CLEAR,0x100);wr(mali,TILER_PWRON,1);','wr(mali,GPU_INT_CLEAR,0x100);if(!gold_config())return;wr(mali,TILER_PWRON,1);')
sub('wr(mali, js + JS_CONFIG_NEXT, JS_CONFIG);','gold_chain[slot]^=1u<<11;\n\twr(mali, js + JS_CONFIG_NEXT, JS_CONFIG|gold_chain[slot]);')
sub('if (finished && (gMaliSubmits<=8 || gMaliSubmits==64 || gMaliSubmits==512))', '''if(gMaliSubmits<=16)redwood_host_keep_add("G27 JS%u done=%u status=%x gpu=%x fault=%x mmu=%x",slot,finished?1u:0u,rd(mali,js+JS_STATUS),rd(mali,GPU_INT_RAWSTAT),rd(mali,0x3c),rd(mali,MMU_INT_RAWSTAT));
        if (finished && (gMaliSubmits==64 || gMaliSubmits==512))''')
sub('/* Tiler also brings up L2 on G57 JM. */','if (rd(mali,GPU_INT_RAWSTAT)&IRQ_RESET_COMPLETED) (void)gold_config();')
p.write_text(s)
PY
diff -u "$W/redwood_mali.c" redwood_mali.c > "$W/kernel.patch" || test $? = 1
cp "$W/../gold23/ft.c" "$F";cp redwood_mali.c "$M";cp RedwoodMali.cpp "$C"
cd "$G";bash ./xnu-build.sh -j2 SOURCE_DIR="$XNU_SRC" > "$D/build.log" 2>&1 || { cp "$D/build.log" "$W/build27.log"; exit 1; }
cp "$XNU_SRC/BUILD/obj/DEVELOPMENT_ARM64_BCM2837/mach.development.bcm2837" "$D/kernel"
python3 - "$D/kernel" <<'PY'
from pathlib import Path
import sys
b=Path(sys.argv[1]).read_bytes()
for n in (b'G27 config JM=',b'G27 JS%u',b'G24 triangle closed',b'G23 JS1 ok=',b'G15 FT3683G',b'GOLD13 resumed',b'_loader_stub_slot',b'_loader_return_timer'):assert n in b,n
print('kernel verified',len(b))
PY
