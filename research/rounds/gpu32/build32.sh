#!/bin/bash
set -euo pipefail
G=/home/builder/hakios/gold-hakios;W=$(cd "$(dirname "$0")" && pwd);T=$G/gold31.lqXCSpel;K=$G/gold32k.nAvUhNJ2
BASE=/home/builder/hakios/YukinoXNU/inputs/xiaomi-gold/boot_a.base.img
D=$(mktemp -d "$G/gold32.XXXXXXXX");echo "$D";cd "$D"
echo "55361ab8e1d1b78641bcb585fc043b668862a08f204d2a9635bd18b6d570bbf2  $T/GOLD31.img" | sha256sum -c -
echo "63e1a3cd53610f5c2bb2b6a4232e931f3bd5b66dd770bda6495bf42e2dccf577  $BASE" | sha256sum -c -
cp "$T"/*.h "$T"/start.S "$T"/link.ld "$T"/build.sh "$T"/mtkloader.c "$T"/gl_test.c "$T"/pan_jm.c "$G/gold26.mr4lulud/inject.c" .
cp -a "$T/root" root
python3 "$W/prepare32.py"
python3 "$W/link32.py"
clang -I"$G/gold15.KMz0REmT/src" -I"$G/userland/src" -target arm64-apple-ios16.5 -isysroot "$G/xnu-deps/sdk/iPhoneOS16.5.xnu.sdk" -fblocks -O1 -fuse-ld=lld -framework CoreFoundation -framework IOKit -dynamiclib -install_name /redwood/lib/libredwood.dylib -lobjc -o root/lib/libredwood.dylib inject.c
clang -target arm64-apple-ios16.5 -isysroot "$G/xnu-deps/sdk/iPhoneOS16.5.xnu.sdk" -fblocks -O1 -fuse-ld=lld -framework CoreFoundation -framework IOKit root/lib/libOSMesa.8.dylib -o root/bin/gl_test gl_test.c
LD_LLD=$(command -v ld.lld) bash build.sh -DMENU_DEFAULT_XNU=1 -DXNU_ROOT_EMMC=0 -DXNU_ROOT_SD=0 -DXNU_CORES=7 -DXNU_WATCH_SECONDS=870 -DXNU_WDT_SECONDS=0 -DXNU_RETURN_AFTER='"600"' -DXNU_EXTRA_ARGS='"cpus=7 mali=00 gpu=0 metal=0 gl=1 caenv=OSMESA_SOFTWARE=1 goldvar=0 var_store=0 fbscale=2 fbtrace=8 fbshot=5 fbshot_w=36 fbshot_every=60 touchscreen=5 gold_hold=1 gold_wake=1 fb_flip=0"' 2>compile.log
python3 "$G/tools/apfs/mkapfs.py" -z --plain fw -o root.apfs redwood=root
for f in bin/gl_test lib/libOSMesa.8.dylib lib/libredwood.dylib sbin/init etc/rc.jobs;do python3 "$G/tools/apfs/apfs.py" cat root.apfs "/$f" | cmp - "root/$f";done
python3 "$G/bootchain/pack_xaga.py" --base "$BASE" --android "$BASE" --loader "$D/mtkloader.bin" --kernel "$K/kernel" --ramdisk "$D/root.apfs" --flashboot "$G/userland/boot.apfs" --out "$D/GOLD32.img" --manifest "$D/GOLD32.json" >pack.log
python3 "$W/../scripts/verify-chain.py" GOLD32.img
python3 - "$W/../scripts/verify-gold14.py" "$T/GOLD31.img" <<'PY'
from pathlib import Path
import sys
s=Path(sys.argv[1]).read_text();exec(s[:s.index('old,android,ref=')]);l,a,e=parse(Path(sys.argv[2]));n,b,f=parse(Path('GOLD32.img'));assert a==b and e['flashboot']==f['flashboot'] and b'G32 AS cfg=' in f['kernel'] and b'gold32_mode' in f['kernel'] and b'G15 FT3683G' in f['kernel'] and f['ramdisk']==Path('root.apfs').read_bytes()
for m in (b'GOLD32-SDF',b'G23 handoff',b'SDF selected=',b'GOLD19b watcher 870s',b'touchscreen=5',b'goldvar=0 var_store=0',b'G31 GPU only'):assert m in n,m
assert b'G27 SD layout valid' not in n and b'G31 mode=' in Path('root/bin/gl_test').read_bytes() and b'G31 draw flags=' in Path('root/lib/libOSMesa.8.dylib').read_bytes()
assert b'G32 RGB verified twice' in Path('root/bin/gl_test').read_bytes() and b'G32 mode=' in Path('root/lib/libOSMesa.8.dylib').read_bytes() and b'G32 desktop' in Path('root/lib/libredwood.dylib').read_bytes()
m=json.loads(Path('GOLD32.json').read_text());assert not m['device_written'] and m['output_sha256']==hashlib.sha256(Path('GOLD32.img').read_bytes()).hexdigest();print('PASS',m['output_sha256'],m['output_bytes'])
PY
cp GOLD32.json "$W/"
cp --update=none GOLD32.img /mnt/c/Users/builder/Desktop/hakios-gold-GOLD32-GPU.img
cmp GOLD32.img /mnt/c/Users/builder/Desktop/hakios-gold-GOLD32-GPU.img
