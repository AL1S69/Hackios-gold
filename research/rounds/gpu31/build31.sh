#!/bin/bash
set -euo pipefail
G=/home/builder/hakios/gold-hakios;W=$(cd "$(dirname "$0")" && pwd);T=$G/gold29pack.h1jn31Rz;K=$G/gold30.CIZW6LOE
BASE=/home/builder/hakios/YukinoXNU/inputs/xiaomi-gold/boot_a.base.img
D=$(mktemp -d "$G/gold31.XXXXXXXX");echo "$D";cd "$D"
echo "6fd364901f2f5f557080b4e3e81b32a74c8658dee4fb9ed01b7a00ce114d8959  $K/GOLD30.img" | sha256sum -c -
echo "63e1a3cd53610f5c2bb2b6a4232e931f3bd5b66dd770bda6495bf42e2dccf577  $BASE" | sha256sum -c -
cp "$K"/*.h "$K"/start.S "$K"/link.ld "$K"/build.sh "$K"/mtkloader.c "$T"/gl_test.c "$W/probe31.h" .
cp -a "$T/root" root
python3 - "$W" <<'PY'
from pathlib import Path
import sys,difflib
W=Path(sys.argv[1]);p=Path('gl_test.c');old=s=p.read_text();assert old==(W/'gold29pack.h1jn31Rz-gl_test.c').read_text()
s=s.replace('#include "vertex28.h"','#include "vertex28.h"\n#include "probe31.h"').replace('probe28();glFinish();','probe31();glFinish();\n            probe28();glFinish();');assert s.count('probe31();')==1;p.write_text(s);(W/'gl31.patch').write_text(''.join(difflib.unified_diff(old.splitlines(True),s.splitlines(True))))
p=Path('mtkloader.c');old=s=p.read_text();a=s.index('    /* md0 has already been loaded:');b=s.index('    if (sampled && g17_probe(',a);s=s[:a]+'    out("G31 GPU only; SD archive disabled\\n");\n'+s[b:];a=s.index('    if(gv_ok){');b=s.index('    if(gold23_gpu)',a);s=s[:a]+s[b:];s=s.replace('GOLD30','GOLD31');assert 'gv_ok' not in s;p.write_text(s);(W/'loader31.patch').write_text(''.join(difflib.unified_diff(old.splitlines(True),s.splitlines(True))))
PY
python3 "$W/mesa31.py"
clang -target arm64-apple-ios16.5 -isysroot "$G/xnu-deps/sdk/iPhoneOS16.5.xnu.sdk" -fblocks -O1 -fuse-ld=lld -framework CoreFoundation -framework IOKit root/lib/libOSMesa.8.dylib -o root/bin/gl_test gl_test.c
LD_LLD=$(command -v ld.lld) bash build.sh -DMENU_DEFAULT_XNU=1 -DXNU_ROOT_EMMC=0 -DXNU_ROOT_SD=0 -DXNU_CORES=7 -DXNU_WATCH_SECONDS=870 -DXNU_WDT_SECONDS=0 -DXNU_RETURN_AFTER='"600"' -DXNU_EXTRA_ARGS='"cpus=7 mali=00 gpu=0 metal=0 gl=1 caenv=OSMESA_SOFTWARE=1 goldvar=0 var_store=0 fbscale=2 fbtrace=8 fbshot=5 fbshot_w=36 fbshot_every=60 touchscreen=5 gold_hold=1 gold_wake=1 fb_flip=0"' 2>compile.log
python3 "$G/tools/apfs/mkapfs.py" -z --plain fw -o root.apfs redwood=root
for f in bin/gl_test lib/libOSMesa.8.dylib lib/libredwood.dylib sbin/init etc/rc.jobs;do python3 "$G/tools/apfs/apfs.py" cat root.apfs "/$f" | cmp - "root/$f";done
python3 "$G/bootchain/pack_xaga.py" --base "$BASE" --android "$BASE" --loader "$D/mtkloader.bin" --kernel "$K/kernel" --ramdisk "$D/root.apfs" --flashboot "$G/userland/boot.apfs" --out "$D/GOLD31.img" --manifest "$D/GOLD31.json" >pack.log
python3 "$W/../scripts/verify-chain.py" GOLD31.img
python3 - "$W/../scripts/verify-gold14.py" "$K/GOLD30.img" <<'PY'
from pathlib import Path
import sys
s=Path(sys.argv[1]).read_text();exec(s[:s.index('old,android,ref=')]);l,a,e=parse(Path(sys.argv[2]));n,b,f=parse(Path('GOLD31.img'));assert a==b and e['flashboot']==f['flashboot'] and e['kernel']==f['kernel'] and f['ramdisk']==Path('root.apfs').read_bytes()
for m in (b'GOLD31-SDF',b'G23 handoff',b'SDF selected=',b'GOLD19b watcher 870s',b'touchscreen=5',b'goldvar=0 var_store=0',b'G31 GPU only'):assert m in n,m
assert b'G27 SD layout valid' not in n and b'G31 mode=' in Path('root/bin/gl_test').read_bytes() and b'G31 draw flags=' in Path('root/lib/libOSMesa.8.dylib').read_bytes()
m=json.loads(Path('GOLD31.json').read_text());assert not m['device_written'] and m['output_sha256']==hashlib.sha256(Path('GOLD31.img').read_bytes()).hexdigest();print('PASS',m['output_sha256'],m['output_bytes'])
PY
cp GOLD31.json "$W/"
cp --update=none GOLD31.img /mnt/c/Users/builder/Desktop/hakios-gold-GOLD31-GPU.img
cmp GOLD31.img /mnt/c/Users/builder/Desktop/hakios-gold-GOLD31-GPU.img
