#!/bin/bash
set -euo pipefail
G=/home/builder/hakios/gold-hakios;W=$(cd "$(dirname "$0")" && pwd);T=$G/gold38pack.oty08j1z;K=$G/${1:?kernel-directory}
BASE=/home/builder/hakios/YukinoXNU/inputs/xiaomi-gold/boot_a.base.img
D=$(mktemp -d "$G/gold39full.XXXXXXXX");echo "$D";cd "$D"
echo "5ab7c40fe3a395c1491b11d59f2013553e8c157a4d4dab2142ab58fb7a761c63  $T/GOLD38.img" | sha256sum -c -
echo "63e1a3cd53610f5c2bb2b6a4232e931f3bd5b66dd770bda6495bf42e2dccf577  $BASE" | sha256sum -c -
cp "$T"/*.h "$T"/start.S "$T"/link.ld "$T"/build.sh "$K"/mtkloader.c "$K"/inject_sb.c .
cp -a "$T/root" root
install -m644 /mnt/d/Gold-16-20F66/gold-zh.plist root/share/gold-zh.plist
clang -I"$G/gold15.KMz0REmT/src" -I"$G/userland/src" -target arm64-apple-ios16.5 -isysroot "$G/xnu-deps/sdk/iPhoneOS16.5.xnu.sdk" -fblocks -O1 -fuse-ld=lld -framework CoreFoundation -framework IOKit -lobjc -dynamiclib -install_name /redwood/lib/libredwood-sb.dylib -o root/lib/libredwood-sb.dylib inject_sb.c
python3 "$W/test39.py" "$K"
LD_LLD=$(command -v ld.lld) bash build.sh -DMENU_DEFAULT_XNU=1 -DXNU_ROOT_EMMC=0 -DXNU_ROOT_SD=1 -DXNU_CORES=7 -DXNU_WATCH_SECONDS=870 -DXNU_WDT_SECONDS=0 -DXNU_RETURN_AFTER='"810"' -DXNU_EXTRA_ARGS='"cpus=7 mali=00 gpu=0 metal=0 gl=1 caenv=OSMESA_SOFTWARE=1 goldvar=0 var_store=0 fbscale=2 fbtrace=1 fbshot=0 fb_hz=90 gold_hz=90 fb_threads=5 fb_queue=3 fb_beat=1 gold_vib=2 gold_keys=1 gold_rtc=1 gold_slots=1 gold_dirty=0 gold_board=6833 gold_wrap=0x10026000 gold_kpd=0x10010000 gold_ci=1 gold_local=1 sb_wallpaper=1 touchscreen=5 gold_hold=1 gold_wake=1 fb_flip=0"' 2>compile.log
python3 "$G/tools/apfs/mkapfs.py" -z --plain fw -o root.apfs redwood=root
for f in bin/gl_test lib/libOSMesa.8.dylib lib/libredwood.dylib lib/libredwood-sb.dylib lib/libredwood-gl.dylib sbin/init etc/var.skel share/wallpaper.jpg share/gold-zh.plist;do python3 "$G/tools/apfs/apfs.py" cat root.apfs "/$f" | cmp - "root/$f";done
python3 "$G/bootchain/pack_xaga.py" --base "$BASE" --android "$BASE" --loader "$D/mtkloader.bin" --kernel "$K/kernel" --ramdisk "$D/root.apfs" --flashboot "$T/flashboot.apfs" --out "$D/GOLD39.img" --manifest "$D/GOLD39.json" >pack.log
python3 "$W/../scripts/verify-chain.py" GOLD39.img
python3 - "$W/../scripts/verify-gold14.py" "$T/GOLD38.img" "$K" <<'PY'
from pathlib import Path
import sys
s=Path(sys.argv[1]).read_text();exec(s[:s.index('old,android,ref=')]);l,a,e=parse(Path(sys.argv[2]));n,b,f=parse(Path('GOLD39.img'));assert a==b and e['flashboot']==f['flashboot'] and f['kernel']==(Path(sys.argv[3])/'kernel').read_bytes() and f['ramdisk']==Path('root.apfs').read_bytes()
for x in [b'GOLD39-SDROOT',b'gold_vib=2',b'gold_dirty=0',b'gold_ci=1 gold_local=1',b'goldvar=0 var_store=0',b'sd_root=1',b'loader_return_after=810',b'gold_hz=90',b'GOLD19b watcher 870s']:assert x in n,x
for x in [b'G39 VIBR sel=',b'G38 RTC epoch=',b'G36 sd0 p2 verified',b'G32 AS cfg=']:assert x in f['kernel'],x
old=Path(sys.argv[2]).parent;changed={str(p) for p in Path('root').rglob('*') if p.is_file() and not p.is_symlink() and (not (old/p).exists() or p.read_bytes()!=(old/p).read_bytes())};assert changed=={'root/share/gold-zh.plist','root/lib/libredwood-sb.dylib'},changed
assert b'G39 CI explicit' in Path('root/lib/libredwood-sb.dylib').read_bytes();assert b'sharegroup' in Path('root/lib/libredwood-gl.dylib').read_bytes();m=json.loads(Path('GOLD39.json').read_text());assert not m['device_written'] and m['output_sha256']==hashlib.sha256(Path('GOLD39.img').read_bytes()).hexdigest();print('PASS',m['output_sha256'],m['output_bytes'])
PY
cp GOLD39.json "$W/"
cp --update=none GOLD39.img /mnt/c/Users/builder/Desktop/hakios-gold-GOLD39-SDROOT.img
cmp GOLD39.img /mnt/c/Users/builder/Desktop/hakios-gold-GOLD39-SDROOT.img
