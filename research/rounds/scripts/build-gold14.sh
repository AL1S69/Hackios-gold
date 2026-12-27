#!/bin/bash
set -euo pipefail
W=$(cd "$(dirname "$0")/.." && pwd)
G=/home/builder/hakios/gold-hakios
T=$G/gold13.ElclDIss
R=/home/builder/hakios/ref/SLNeko-XNU/userland
BASE=/home/builder/hakios/YukinoXNU/inputs/xiaomi-gold/boot_a.base.img
D=$(mktemp -d "$G/gold14.XXXXXXXX"); echo "$D"; cd "$D"
check(){ echo "$1  $2" | sha256sum -c -; }
check b4c9ee63345c48d1750a219926d3aadb5c8805c5fe901d6e3d529460558e9e76 "$T/GOLD13.img"
check a2c43afb5c9c41d5937d432ccfb049e9f2ff310ba40b5ad3a44a617cae6c6b98 "$T/kernel"
check 63e1a3cd53610f5c2bb2b6a4232e931f3bd5b66dd770bda6495bf42e2dccf577 "$BASE"
cp -a "$R/src" src
cp -a "$G/gold11b.qfZ4FCBK/root" root
cp "$T"/*.h "$T"/start.S "$T"/link.ld "$T"/build.sh "$T"/mtkloader.c .
cp "$G/gold12.tLPmrvO0/root/var/mobile/Library/Preferences/com.apple.migration.plist" root/var/mobile/Library/Preferences/
python3 "$W/scripts/gold14-user.py"
for f in inject.c inject_sb.c; do diff -u "$R/src/$f" "src/$f" >>user.patch || test $? = 1; done
cp user.patch "$W/gold11/xaga-review/gold14.patch"
cc=(clang -target arm64-apple-ios16.5 -isysroot "$G/xnu-deps/sdk/iPhoneOS16.5.xnu.sdk" -fblocks -O1 -fuse-ld=lld -Werror=implicit-function-declaration)
for f in nullxpc cputop; do "${cc[@]}" -o "root/bin/$f" src/$f.c; done
for f in inject inject_sb; do
 name=libredwood.dylib; if [ "$f" = inject_sb ]; then name=libredwood-sb.dylib; fi
 "${cc[@]}" -dynamiclib -install_name /redwood/lib/$name -framework CoreFoundation -framework IOKit -lobjc -o root/lib/$name src/$f.c
done
python3 - <<'PY'
from pathlib import Path
p=Path('mtkloader.c');s=p.read_text(); assert 'GOLD13 watcher 870s' in s
s=s.replace('GOLD13 ','GOLD14 ').replace('gold_match(p+j,gold_saved.n-j,"GOLD14 ")','gold_match(p+j,gold_saved.n-j,"GOLD13 ") && !gold_match(p+j,gold_saved.n-j,"G14 ")');p.write_text(s)
PY
LD_LLD=$(command -v ld.lld) bash build.sh -DMENU_DEFAULT_XNU=1 -DXNU_ROOT_EMMC=0 -DXNU_ROOT_SD=0 -DXNU_CORES=7 -DXNU_WATCH_SECONDS=870 -DXNU_WDT_SECONDS=0 -DXNU_RETURN_AFTER='"600"' -DXNU_EXTRA_ARGS='"cpus=7 mali=0 gpu=0 metal=0 gl=1 caenv=GALLIUM_DRIVER=softpipe caenv=LIBGL_ALWAYS_SOFTWARE=1 fbscale=2 fbtrace=8 fbshot=5 fbshot_w=36 fbshot_every=60 touchscreen=4 gold_hold=1 gold_wake=1 fb_flip=0"'
python3 "$G/tools/apfs/mkapfs.py" -z --plain fw -o root.apfs redwood=root
for f in etc/rc etc/rc.jobs etc/var.skel etc/inject.conf lib/libredwood.dylib lib/libredwood-sb.dylib lib/libredwood-gl.dylib lib/libOSMesa.8.dylib sbin/init bin/nullxpc bin/cputop bin/rwtouch var/mobile/Library/Preferences/com.apple.migration.plist LaunchDaemons/com.redwood.demo.plist LaunchDaemons/com.redwood.nullcomm.plist; do
 python3 "$G/tools/apfs/apfs.py" cat root.apfs "/$f" | cmp - "root/$f"
done
python3 "$G/bootchain/pack_xaga.py" --base "$BASE" --android "$BASE" --loader "$D/mtkloader.bin" --kernel "$T/kernel" --ramdisk "$D/root.apfs" --flashboot "$G/userland/boot.apfs" --out "$D/GOLD14.img" --manifest "$D/GOLD14.json" >pack.log
python3 "$W/scripts/verify-chain.py" GOLD14.img
python3 "$W/scripts/verify-gold14.py" "$T/GOLD13.img"
cp GOLD14.json "$W/gold11/xaga-review/"
