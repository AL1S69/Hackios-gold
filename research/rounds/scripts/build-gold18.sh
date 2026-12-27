#!/bin/bash
set -euo pipefail
G=/home/builder/hakios/gold-hakios
W=$(cd "$(dirname "$0")/../gold18" && pwd)
T=$G/gold17.7WEMEV4J
BASE=/home/builder/hakios/YukinoXNU/inputs/xiaomi-gold/boot_a.base.img
D=$(mktemp -d "$G/gold18.XXXXXXXX");echo "$D";cd "$D"
echo "c0f9d5702a2521b6cf6ca705d57aced0ac2dad74fd385bf79ae02b3d273d7768  $T/GOLD17.img" | sha256sum -c -
echo "63e1a3cd53610f5c2bb2b6a4232e931f3bd5b66dd770bda6495bf42e2dccf577  $BASE" | sha256sum -c -
cp "$T"/*.h "$T"/start.S "$T"/link.ld "$T"/build.sh "$T"/mtkloader.c "$W/mfg0.h" .
for f in mtkloader.c gold16_probe.h gold17_power.h; do cmp "$f" "$W/$f"; done
clang -Wall -Wextra -Werror -Wno-unused-function "$W/test_cycle.c" -o test_cycle
./test_cycle
python3 - <<'PY'
from pathlib import Path
p=Path('mtkloader.c');s=p.read_text().replace('GOLD17 ','GOLD18 ')
a='#include "gold17_power.h"';b='g16_probe("before SD");';c='g16_probe("after SD");';d='if (sampled) (void)g17_probe("after SD");'
for k in [a,b,c,d]:assert s.count(k)==1,k
s=s.replace(a,a+'\n#include "mfg0.h"').replace(b,'').replace(c,'').replace(d,'''if (sampled && g17_probe("after SD") && gold_elapsed()<800) {
        if (g18_cycle()<0) { plog_flush(); reset_board(); }
    } else out("G18 SKIP communication or time budget\\n");''');p.write_text(s)
PY
diff -u "$T/mtkloader.c" mtkloader.c > "$W/loader18.patch" || test $? = 1
LD_LLD=$(command -v ld.lld) bash build.sh -DMENU_DEFAULT_XNU=1 -DXNU_ROOT_EMMC=0 -DXNU_ROOT_SD=0 -DXNU_CORES=7 -DXNU_WATCH_SECONDS=870 -DXNU_WDT_SECONDS=0 -DXNU_RETURN_AFTER='"600"' -DXNU_EXTRA_ARGS='"cpus=7 mali=0 gpu=0 metal=0 gl=1 caenv=GALLIUM_DRIVER=softpipe caenv=LIBGL_ALWAYS_SOFTWARE=1 fbscale=2 fbtrace=8 fbshot=5 fbshot_w=36 fbshot_every=60 touchscreen=5 gold_hold=1 gold_wake=1 fb_flip=0"'
python3 "$G/bootchain/pack_xaga.py" --base "$BASE" --android "$BASE" --loader "$D/mtkloader.bin" --kernel "$G/gold15.KMz0REmT/kernel" --ramdisk "$G/gold15.KMz0REmT/root.apfs" --flashboot "$G/userland/boot.apfs" --out "$D/GOLD18.img" --manifest "$D/GOLD18.json" >pack.log
python3 "$W/../scripts/verify-chain.py" GOLD18.img
python3 - "$W/../scripts/verify-gold14.py" "$T/GOLD17.img" <<'PY'
from pathlib import Path
import sys
s=Path(sys.argv[1]).read_text();exec(s[:s.index('old,android,ref=')]);l,a,e=parse(Path(sys.argv[2]));n,b,f=parse(Path('GOLD18.img'));assert a==b and e==f
args=lambda x:x.split(b'debug=0x8 serial=3 rd=md0 ',1)[1].split(b'\0',1)[0]
assert args(l)==args(n) and b'mali=0' in args(n) and b'touchscreen=5' in args(n)
for m in (b'GOLD18 watcher 870s',b'G17 DEW OK',b'G18 protection enable=',b'PASS MFG0 restored',b'rollback failed RESET',b'GOLD18 VTP'):assert m in n,m
assert b'G16 GPU_ID=' not in n
m=json.loads(Path('GOLD18.json').read_text());assert not m['device_written'] and m['output_sha256']==hashlib.sha256(Path('GOLD18.img').read_bytes()).hexdigest();print('PASS unchanged Android, kernel, md1, flashboot and boot args',m['output_sha256'],m['output_bytes'])
PY
cp GOLD18.json "$W/"
