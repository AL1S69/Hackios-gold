#!/bin/bash
set -euo pipefail
G=/home/builder/hakios/gold-hakios
W=$(cd "$(dirname "$0")" && pwd);T=$G/gold24pack.io4zdcT3;K=$G/gold24.lnPZQI2j
BASE=/home/builder/hakios/YukinoXNU/inputs/xiaomi-gold/boot_a.base.img
D=$(mktemp -d "$G/gold25pack.XXXXXXXX"); echo "$D";cd "$D"
echo "8f6114ee1db49302d7babc61d4251e8dbf6563fcd36e9a2a6f69df8b518cbba5  $T/GOLD24.img" | sha256sum -c -
echo "63e1a3cd53610f5c2bb2b6a4232e931f3bd5b66dd770bda6495bf42e2dccf577  $BASE" | sha256sum -c -
cp "$T"/*.h "$T"/start.S "$T"/link.ld "$T"/build.sh "$T"/mtkloader.c .
cp -a "$T/root" root
cp "$W/geometry.h" .
install -m755 "$G/gold25.3yci0cg3/libOSMesa.8.dylib" root/lib/libOSMesa.8.dylib
python3 "$W/prepare25.py"
CL=(clang -I"$G/gold15.KMz0REmT/src" -I"$G/userland/src" -target arm64-apple-ios16.5 -isysroot "$G/xnu-deps/sdk/iPhoneOS16.5.xnu.sdk" -fblocks -O1 -fuse-ld=lld -framework CoreFoundation -framework IOKit)
"${CL[@]}" -dynamiclib -install_name /redwood/lib/libredwood.dylib -lobjc -o root/lib/libredwood.dylib inject.c
"${CL[@]}" root/lib/libOSMesa.8.dylib -o root/bin/gl_test gl_test.c
LD_LLD=$(command -v ld.lld) bash build.sh -DMENU_DEFAULT_XNU=1 -DXNU_ROOT_EMMC=0 -DXNU_ROOT_SD=0 -DXNU_CORES=7 -DXNU_WATCH_SECONDS=870 -DXNU_WDT_SECONDS=0 -DXNU_RETURN_AFTER='"600"' -DXNU_EXTRA_ARGS='"cpus=7 mali=00 gpu=0 metal=0 gl=1 caenv=OSMESA_SOFTWARE=1 fbscale=2 fbtrace=8 fbshot=5 fbshot_w=36 fbshot_every=60 touchscreen=5 gold_hold=1 gold_wake=1 fb_flip=0"' 2>compile.log || { cp compile.log "$W/compile.log";exit 1; }
python3 "$G/tools/apfs/mkapfs.py" -z --plain fw -o root.apfs redwood=root
for f in bin/gl_test lib/libOSMesa.8.dylib lib/libredwood.dylib lib/libredwood-sb.dylib lib/libredwood-gl.dylib sbin/init etc/var.skel etc/rc.jobs;do python3 "$G/tools/apfs/apfs.py" cat root.apfs "/$f" | cmp - "root/$f";done
python3 "$G/bootchain/pack_xaga.py" --base "$BASE" --android "$BASE" --loader "$D/mtkloader.bin" --kernel "$K/kernel" --ramdisk "$D/root.apfs" --flashboot "$G/userland/boot.apfs" --out "$D/GOLD25.img" --manifest "$D/GOLD25.json" >pack.log
python3 "$W/../scripts/verify-chain.py" GOLD25.img
python3 - "$W/../scripts/verify-gold14.py" "$T/GOLD24.img" "$K" <<'PY'
from pathlib import Path
import sys
s=Path(sys.argv[1]).read_text();exec(s[:s.index('old,android,ref=')]);l,a,e=parse(Path(sys.argv[2]));n,b,f=parse(Path('GOLD25.img'));assert a==b and e['flashboot']==f['flashboot'] and f['ramdisk']==Path('root.apfs').read_bytes() and f['kernel']==(Path(sys.argv[3])/'kernel').read_bytes()
for m in (b'GOLD25-SDF',b'G23 handoff',b'SDF selected=',b'GOLD19b watcher 870s',b'touchscreen=5',b'mali=00',b'OSMESA_SOFTWARE=1'):assert m in n,m
for m in (b'G23 client role=',b'G23 JS1 ok=',b'G24 triangle closed',b'G23 XNU reached=',b'G15 FT3683G',b'GOLD13 resumed',b'gold23_gate',b'G24 retired JS'):assert m in f['kernel'],m
assert b'G25 triangle ' in Path('root/bin/gl_test').read_bytes() and b'G25 compositor gate=' in Path('root/lib/libredwood.dylib').read_bytes()
assert hashlib.sha256(Path('root/lib/libOSMesa.8.dylib').read_bytes()).hexdigest()=='9780678f3f4191452b08ede6fadd69b53776e63f8ba0cd9ef21229bfbc809a89'
m=json.loads(Path('GOLD25.json').read_text());assert not m['device_written'] and m['output_sha256']==hashlib.sha256(Path('GOLD25.img').read_bytes()).hexdigest();print('PASS',m['output_sha256'],m['output_bytes'])
PY
cp GOLD25.json "$W/"
