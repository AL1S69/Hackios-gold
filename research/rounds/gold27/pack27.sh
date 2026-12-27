#!/bin/bash
set -euo pipefail
G=/home/builder/hakios/gold-hakios;W=$(cd "$(dirname "$0")" && pwd);T=$G/gold26pack.XeYPXMGr;K=$G/gold27sd.nZy1RA4V
BASE=/home/builder/hakios/YukinoXNU/inputs/xiaomi-gold/boot_a.base.img
D=$(mktemp -d "$G/gold27final.XXXXXXXX");echo "$D";cd "$D"
check(){ echo "$1  $2" | sha256sum -c -; }
check cfb16d9ba196d73878c94944b2545fc714f5ad7fd039c970f5b475fbd4177df0 "$T/GOLD26.img"
check 63e1a3cd53610f5c2bb2b6a4232e931f3bd5b66dd770bda6495bf42e2dccf577 "$BASE"
cp "$T"/*.h "$T"/start.S "$T"/link.ld "$T"/build.sh "$T"/mtkloader.c "$W/layout.h" "$W/compute.h" .
cmp geometry.h "$W/../gold26/geometry.h"
cp -a "$G/gold27pack.u85qired/root" root
check d69a32e0cdacea5fbcf6475afa787211135a5a87a74a903c800018382c44df81 root/lib/libOSMesa.8.dylib
clang -Wall -Wextra -Werror "$W/test_layout.c" -o testlayout
python3 - "$W/../persist/gold-ios-deploy.sh" <<'PY' | ./testlayout
import sys,re
from pathlib import Path
s=Path(sys.argv[1]).read_text();sys.stdout.buffer.write(bytes.fromhex(re.search(r'if \[ "\$entries" = \'([0-9a-f]{132})',s)[1]))
PY
python3 "$W/prepare27.py"
export PATH="$G/xnu-deps/host/bin:$PATH"
CC=(xnu-clang -arch arm64 -Os -static -nostdlib -ffreestanding -fno-stack-protector -fno-builtin -Wall -Wextra)
"${CC[@]}" -I"$G/userland/libmini" -Wl,-e,_start -Wl,-pagezero_size,0x100000000 -o root/bin/var_store var_store.c "$G/userland/obj/mini.o" "$G/userland/obj/start.o"
CL=(clang -I"$G/gold15.KMz0REmT/src" -I"$G/userland/src" -target arm64-apple-ios16.5 -isysroot "$G/xnu-deps/sdk/iPhoneOS16.5.xnu.sdk" -fblocks -O1 -fuse-ld=lld -framework CoreFoundation -framework IOKit)
"${CL[@]}" -dynamiclib -install_name /redwood/lib/libredwood.dylib -lobjc -o root/lib/libredwood.dylib inject.c
"${CL[@]}" root/lib/libOSMesa.8.dylib -o root/bin/gl_test gl_test.c
LD_LLD=$(command -v ld.lld) bash build.sh -DMENU_DEFAULT_XNU=1 -DXNU_ROOT_EMMC=0 -DXNU_ROOT_SD=0 -DXNU_CORES=7 -DXNU_WATCH_SECONDS=870 -DXNU_WDT_SECONDS=0 -DXNU_RETURN_AFTER='"600"' -DXNU_EXTRA_ARGS='"cpus=7 mali=00 gpu=0 metal=0 gl=1 caenv=OSMESA_SOFTWARE=1 goldvar=0 var_store=1 var_save_ms=20000 fbscale=2 fbtrace=8 fbshot=5 fbshot_w=36 fbshot_every=60 touchscreen=5 gold_hold=1 gold_wake=1 fb_flip=0"' 2>compile.log || { cp compile.log "$W/compile.log";exit 1; }
python3 "$G/tools/apfs/mkapfs.py" -z --plain fw -o root.apfs redwood=root
for f in bin/var_store LaunchDaemons/com.redwood.varstore.plist bin/gl_test lib/libOSMesa.8.dylib lib/libredwood.dylib lib/libredwood-sb.dylib lib/libredwood-gl.dylib sbin/init etc/var.skel etc/rc.jobs;do python3 "$G/tools/apfs/apfs.py" cat root.apfs "/$f" | cmp - "root/$f";done
python3 "$G/bootchain/pack_xaga.py" --base "$BASE" --android "$BASE" --loader "$D/mtkloader.bin" --kernel "$K/kernel" --ramdisk "$D/root.apfs" --flashboot "$G/userland/boot.apfs" --out "$D/GOLD27.img" --manifest "$D/GOLD27.json" >pack.log
python3 "$W/../scripts/verify-chain.py" GOLD27.img
python3 - "$W/../scripts/verify-gold14.py" "$T/GOLD26.img" "$K" <<'PY'
from pathlib import Path
import sys,plistlib
s=Path(sys.argv[1]).read_text();exec(s[:s.index('old,android,ref=')]);t=Path(sys.argv[2]);l,a,e=parse(t);n,b,f=parse(Path('GOLD27.img'));assert a==b and e['flashboot']==f['flashboot'] and f['ramdisk']==Path('root.apfs').read_bytes() and f['kernel']==(Path(sys.argv[3])/'kernel').read_bytes()
for m in (b'GOLD27-SDF',b'G23 handoff',b'SDF selected=',b'GOLD19b watcher 870s',b'touchscreen=5',b'mali=00',b'goldvar=0 var_store=1',b'G27 SD layout valid',b'GOLD-IOSDATA-v1'):assert m in n,m
for m in (b'G27 SD verified',b'G27 JS%u',b'G27 config JM=',b'G15 FT3683G',b'G27 SD header',b'gold23_gate'):assert m in f['kernel'],m
for p,m in [('bin/gl_test',b'G27 compute'),('lib/libOSMesa.8.dylib',b'G27 post'),('bin/var_store',b'G27 VAR restored'),('lib/libredwood.dylib',b'G27 compositor')]:assert m in Path('root',p).read_bytes()
assert b'/dev/rufs_iosdata' not in Path('root/bin/var_store').read_bytes();assert plistlib.loads(Path('root/LaunchDaemons/com.redwood.varstore.plist').read_bytes())['ProgramArguments']==['/redwood/bin/var_store','watch']
m=json.loads(Path('GOLD27.json').read_text());assert not m['device_written'] and m['output_sha256']==hashlib.sha256(Path('GOLD27.img').read_bytes()).hexdigest();print('PASS',m['output_sha256'],m['output_bytes'])
PY
cp GOLD27.json "$W/"
