#!/bin/bash
set -euo pipefail
G=/home/builder/hakios/gold-hakios
W=$(cd "$(dirname "$0")" && pwd)
T=$G/sdfast.xktN7Pch
BASE=/home/builder/hakios/YukinoXNU/inputs/xiaomi-gold/boot_a.base.img
D=$(mktemp -d "$G/gold20.XXXXXXXX");echo "$D";cd "$D"
echo "fb5cfd589e7a5513ba99533322e71a28a6d22b68d0d8da6f6f2e7a0d7af3ed7e  $T/SDF.img" | sha256sum -c -
echo "63e1a3cd53610f5c2bb2b6a4232e931f3bd5b66dd770bda6495bf42e2dccf577  $BASE" | sha256sum -c -
cp "$T"/*.h "$T"/start.S "$T"/link.ld "$T"/build.sh "$T"/mtkloader.c "$W/job20.h" .
for f in mtkloader.c gpu19.h mfg0.h gold16_probe.h gold17_power.h; do cmp "$f" "$W/$f"; done
clang -O2 -Wall -Wextra -Werror "$W/test20.c" -o test20
./test20
python3 - <<'PY'
from pathlib import Path
p=Path('gpu19.h');s=p.read_text();a='/* A negative result';assert s.count(a)==1
s=s.replace(a,'#include "job20.h"\n'+a);a='                out("\\n");plog_flush();\n            }\n            if(cg&1)';assert s.count(a)==1
s=s.replace(a,r'''                out("\n");plog_flush();
                if (identified && id==0x90930010 && rd32(G16_GPU+0x14)==0x2830 &&
                    rd32(G16_GPU+0x18)==0xff && rd32(G16_GPU+0x1c)==7 &&
                    rd32(G16_GPU+0x110)==1 && rd32(G16_GPU+0x120)==1 &&
                    !rd32(G16_GPU+0x104) && !rd32(G16_GPU+0x114) && !rd32(G16_GPU+0x124)) {
                    if(j20_run(way)<0){out("G20 stop: no confirmed quiescence; reset\n");plog_flush();return -1;}
                } else out("G20 skip: capability mismatch\n");
            }
            if(cg&1)''');p.write_text(s)
p=Path('mtkloader.c');s=p.read_text();s=s.replace('XNU_WATCH_SECONDS == 870','XNU_WATCH_SECONDS == 60').replace('GOLD19b watcher 870s','GOLD20 watcher 60s').replace('gold_elapsed() < 885','gold_elapsed() < 65');i=s.index('\tout("GOLD19b-SDF SD->RAM:');j=s.index('\tjump_to_kernel(',i);end=s.index('\n}',j)
s=s[:i]+r'''    out("GOLD20 G57 standalone JM test; no SD preload; reset to Android\n");
    marker_set(MARK_DONE);plog_flush();watcher_start();
    _Static_assert(SYSTEM_PA >= XNU_PHYS_BASE && SYSTEM_PA + 20480 <= XNU_PHYS_BASE + XNU_MEM_SIZE, "scratch outside DRAM");
    if(!watcher_started || pi.ufs || rd_pa>SYSTEM_PA || rd_size>SYSTEM_PA-rd_pa || gold_elapsed()>=45) {
        out("G20 skip: timer or scratch\n");
    } else if(g17_probe("JM preflight")) {
        int rc=g19_probe();
        out(rc<0?"G20 reset required by postcheck or abort\n":"G20 probe finished\n");
    }
    out("G20 end; reset to Android\n");plog_flush();reset_board();'''+s[end:];p.write_text(s)
PY
for f in mtkloader.c gpu19.h; do diff -u "$T/$f" "$f" > "$W/$f.patch" || test $? = 1;done
LD_LLD=$(command -v ld.lld) bash build.sh -DMENU_DEFAULT_XNU=1 -DXNU_ROOT_EMMC=0 -DXNU_ROOT_SD=0 -DXNU_CORES=7 -DXNU_WATCH_SECONDS=60 -DXNU_WDT_SECONDS=0 -DXNU_RETURN_AFTER='"0"' -DXNU_EXTRA_ARGS='"cpus=7 mali=0"'
python3 "$G/bootchain/pack_xaga.py" --base "$BASE" --android "$BASE" --loader "$D/mtkloader.bin" --kernel "$G/gold15.KMz0REmT/kernel" --ramdisk "$G/gold19.DyqhuC0H/root.apfs" --flashboot "$G/userland/boot.apfs" --out "$D/GOLD20.img" --manifest "$D/GOLD20.json" >pack.log
python3 "$W/../scripts/verify-chain.py" GOLD20.img
python3 - "$W/../scripts/verify-gold14.py" "$T/SDF.img" <<'PY'
from pathlib import Path
import sys
s=Path(sys.argv[1]).read_text();exec(s[:s.index('old,android,ref=')]);l,a,e=parse(Path(sys.argv[2]));n,b,f=parse(Path('GOLD20.img'));assert a==b and e==f
for m in (b'GOLD20 watcher 60s',b'G19 GPU_ID=',b'G20 PASS isolated writeback',b'G20 JS1 WRITE_VALUE start',b'G20 end; reset to Android',b'G20 AS or slot not ready'):assert m in n,m
assert b'Jumping to XNU' not in n and b'SDF selected=' not in n
m=json.loads(Path('GOLD20.json').read_text());assert not m['device_written'] and m['output_sha256']==hashlib.sha256(Path('GOLD20.img').read_bytes()).hexdigest();print('PASS',m['output_sha256'],m['output_bytes'])
PY
cp GOLD20.json "$W/"
