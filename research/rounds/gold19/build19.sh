#!/bin/bash
set -euo pipefail
G=/home/builder/hakios/gold-hakios
W=$(cd "$(dirname "$0")" && pwd)
T=$G/gold18.d49swsZe
P=$G/gold15.KMz0REmT
V=${1:-$G/v9.4qwk5s7a}
BASE=/home/builder/hakios/YukinoXNU/inputs/xiaomi-gold/boot_a.base.img
D=$(mktemp -d "$G/gold19.XXXXXXXX");echo "$D";cd "$D"
check(){ echo "$1  $2" | sha256sum -c -; }
check d5027b4804d6ff5c56a17e78dd4ef71c11579305d71023971ea4a397f8749b9d "$T/GOLD18.img"
check 63e1a3cd53610f5c2bb2b6a4232e931f3bd5b66dd770bda6495bf42e2dccf577 "$BASE"
check 87d7c679fa6067d52e4a4d134f31a93c99ed82b398442f45061dadd8fa17be59 "$V/libOSMesa.8.dylib"
cp "$T"/*.h "$T"/start.S "$T"/link.ld "$T"/build.sh "$T"/mtkloader.c "$W/gpu19.h" .
for f in mtkloader.c gold16_probe.h gold17_power.h mfg0.h; do cmp "$f" "$W/$f"; done
clang -Wall -Wextra -Werror -Wno-unused-function "$W/test19.c" -o test19
./test19
python3 - <<'PY'
from pathlib import Path
p=Path('mtkloader.c');s=p.read_text().replace('GOLD18 ','GOLD19 ')
a='#include "mfg0.h"';b='if (g18_cycle()<0) { plog_flush(); reset_board(); }'
assert s.count(a)==s.count(b)==1
s=s.replace(a,a+'\n#include "gpu19.h"').replace(b,r'''int result=g19_probe();
        if (result<0) { out("G19 state uncertain or changed; warm reset to Android\n");plog_flush();reset_board(); }
        out(result ? "G19 restored; softpipe\n" : "G19 skipped or unavailable; softpipe\n");''').replace('G18 SKIP communication','G19 SKIP communication');p.write_text(s)
PY
diff -u "$T/mtkloader.c" mtkloader.c > "$W/loader19.patch" || test $? = 1
LD_LLD=$(command -v ld.lld) bash build.sh -DMENU_DEFAULT_XNU=1 -DXNU_ROOT_EMMC=0 -DXNU_ROOT_SD=0 -DXNU_CORES=7 -DXNU_WATCH_SECONDS=870 -DXNU_WDT_SECONDS=0 -DXNU_RETURN_AFTER='"600"' -DXNU_EXTRA_ARGS='"cpus=7 mali=0 gpu=0 metal=0 gl=1 caenv=GALLIUM_DRIVER=softpipe caenv=LIBGL_ALWAYS_SOFTWARE=1 caenv=OSMESA_SOFTWARE=1 fbscale=2 fbtrace=8 fbshot=5 fbshot_w=36 fbshot_every=60 touchscreen=5 gold_hold=1 gold_wake=1 fb_flip=0"'
cp -a "$P/root" root
install -m755 "$V/libOSMesa.8.dylib" root/lib/libOSMesa.8.dylib
python3 "$G/tools/apfs/mkapfs.py" -z --plain fw -o root.apfs redwood=root
for f in lib/libOSMesa.8.dylib lib/libredwood.dylib lib/libredwood-sb.dylib lib/libredwood-gl.dylib sbin/init etc/var.skel etc/rc.jobs;do python3 "$G/tools/apfs/apfs.py" cat root.apfs "/$f" | cmp - "root/$f";done
python3 "$G/bootchain/pack_xaga.py" --base "$BASE" --android "$BASE" --loader "$D/mtkloader.bin" --kernel "$P/kernel" --ramdisk "$D/root.apfs" --flashboot "$G/userland/boot.apfs" --out "$D/GOLD19.img" --manifest "$D/GOLD19.json" >pack.log
python3 "$W/../scripts/verify-chain.py" GOLD19.img
python3 - "$W/../scripts/verify-gold14.py" "$T/GOLD18.img" "$P" <<'PY'
from pathlib import Path
import sys
s=Path(sys.argv[1]).read_text();exec(s[:s.index('old,android,ref=')]);l,a,e=parse(Path(sys.argv[2]));n,b,f=parse(Path('GOLD19.img'));assert a==b and e['kernel']==f['kernel'] and e['flashboot']==f['flashboot'] and f['ramdisk']==Path('root.apfs').read_bytes()
assert [str(p) for p in Path('root').rglob('*') if p.is_file() and p.read_bytes()!=(Path(sys.argv[3])/p).read_bytes()]==['root/lib/libOSMesa.8.dylib']
args=lambda x:x.split(b'debug=0x8 serial=3 rd=md0 ',1)[1].split(b'\0',1)[0]
assert args(l).replace(b' fbscale',b' caenv=OSMESA_SOFTWARE=1 fbscale')==args(n)
for m in (b'GOLD19 watcher 870s',b'G19 GPU_ID=',b'G19 starting MFG',b'G19 state uncertain',b'GOLD19 VTP'):assert m in n,m
m=json.loads(Path('GOLD19.json').read_text());assert not m['device_written'] and m['output_sha256']==hashlib.sha256(Path('GOLD19.img').read_bytes()).hexdigest();print('PASS',m['output_sha256'],m['output_bytes'])
PY
cp GOLD19.json "$W/"
