#!/bin/bash
set -euo pipefail
G=/home/builder/hakios/gold-hakios;W=$(cd "$(dirname "$0")" && pwd);T=$G/gold34pack.HMhx41fR;K=$G/gold35k.Q9gG8NKh
BASE=/home/builder/hakios/YukinoXNU/inputs/xiaomi-gold/boot_a.base.img
D=$(mktemp -d "$G/gold35pack.XXXXXXXX");echo "$D";cd "$D"
echo "4adee27299eaccef2063437ee0c717a4cf60e533ea30efa10166f31edaf545a6  $T/GOLD34.img" | sha256sum -c -
echo "63e1a3cd53610f5c2bb2b6a4232e931f3bd5b66dd770bda6495bf42e2dccf577  $BASE" | sha256sum -c -
cp "$T"/*.h "$T"/start.S "$T"/link.ld "$T"/build.sh "$K"/mtkloader.c "$K"/inject.c "$K"/inject_sb.c .
cp -a "$T/root" root
python3 - <<'PY'
import plistlib
from pathlib import Path
p=Path('root/LaunchDaemons/com.apple.chronod.plist');old=plistlib.loads(p.read_bytes());assert old['ThrottleInterval']=='3';v=dict(old,ThrottleInterval=3);p.write_bytes(plistlib.dumps(v,fmt=plistlib.FMT_BINARY,sort_keys=False));assert plistlib.loads(p.read_bytes())==v
assert 'G35 battery UI' in Path('inject_sb.c').read_text()
PY
CL=(clang -I"$G/gold15.KMz0REmT/src" -I"$G/userland/src" -target arm64-apple-ios16.5 -isysroot "$G/xnu-deps/sdk/iPhoneOS16.5.xnu.sdk" -fblocks -O1 -fuse-ld=lld -framework CoreFoundation -framework IOKit -lobjc -dynamiclib)
"${CL[@]}" -install_name /redwood/lib/libredwood.dylib -o root/lib/libredwood.dylib inject.c
"${CL[@]}" -install_name /redwood/lib/libredwood-sb.dylib -o root/lib/libredwood-sb.dylib inject_sb.c
LD_LLD=$(command -v ld.lld) bash build.sh -DMENU_DEFAULT_XNU=1 -DXNU_ROOT_EMMC=0 -DXNU_ROOT_SD=0 -DXNU_CORES=7 -DXNU_WATCH_SECONDS=870 -DXNU_WDT_SECONDS=0 -DXNU_RETURN_AFTER='"600"' -DXNU_EXTRA_ARGS='"cpus=7 mali=00 gpu=0 metal=0 gl=1 caenv=OSMESA_SOFTWARE=1 goldvar=0 var_store=0 fbscale=2 fbtrace=1 fbshot=0 fb_hz=90 gold_hz=90 fb_threads=5 fb_queue=3 fb_beat=1 gold_keys=1 sb_wallpaper=1 touchscreen=5 gold_hold=1 gold_wake=1 fb_flip=0"' 2>compile.log
python3 "$G/tools/apfs/mkapfs.py" -z --plain fw -o root.apfs redwood=root
for f in bin/gl_test lib/libOSMesa.8.dylib lib/libredwood.dylib lib/libredwood-sb.dylib lib/libredwood-gl.dylib sbin/init etc/rc.jobs LaunchDaemons/com.apple.chronod.plist share/wallpaper.jpg;do python3 "$G/tools/apfs/apfs.py" cat root.apfs "/$f" | cmp - "root/$f";done
python3 "$G/bootchain/pack_xaga.py" --base "$BASE" --android "$BASE" --loader "$D/mtkloader.bin" --kernel "$K/kernel" --ramdisk "$D/root.apfs" --flashboot "$G/userland/boot.apfs" --out "$D/GOLD35.img" --manifest "$D/GOLD35.json" >pack.log
python3 "$W/../scripts/verify-chain.py" GOLD35.img
python3 - "$W/../scripts/verify-gold14.py" "$T/GOLD34.img" "$K" <<'PY'
from pathlib import Path
import sys
s=Path(sys.argv[1]).read_text();exec(s[:s.index('old,android,ref=')]);l,a,e=parse(Path(sys.argv[2]));n,b,f=parse(Path('GOLD35.img'));assert a==b and e['flashboot']==f['flashboot'] and f['kernel']==(Path(sys.argv[3])/'kernel').read_bytes() and f['ramdisk']==Path('root.apfs').read_bytes()
for m in (b'GOLD35-SDF',b'G23 handoff',b'SDF selected=',b'GOLD19b watcher 870s',b'touchscreen=5',b'goldvar=0 var_store=0',b'gold_keys=1',b'gold_hz=90',b'fb_threads=5'):assert m in n,m
for m in (b'G35 frames=',b'G35 battery present=',b'G34 keys PMIC=',b'G32 AS cfg=',b'G15 FT3683G',b'gold32_mode'):assert m in f['kernel'],m
assert b'G35 target=90' in Path('root/lib/libredwood.dylib').read_bytes() and b'G34 wallpaper: attached' in Path('root/lib/libredwood-sb.dylib').read_bytes()
old=Path(sys.argv[2]).parent;changed={str(p) for p in Path('root').rglob('*') if p.is_file() and not p.is_symlink() and (not (old/p).exists() or p.read_bytes()!=(old/p).read_bytes())};assert changed=={'root/LaunchDaemons/com.apple.chronod.plist','root/lib/libredwood.dylib','root/lib/libredwood-sb.dylib'},changed
assert hashlib.sha256(Path('root/lib/libOSMesa.8.dylib').read_bytes()).hexdigest()=='44b22bd06ecf0b04c07c5119687b0e86477e25d6d5dbb0cdf739d304334ea497'
m=json.loads(Path('GOLD35.json').read_text());assert not m['device_written'] and m['output_sha256']==hashlib.sha256(Path('GOLD35.img').read_bytes()).hexdigest();print('PASS',m['output_sha256'],m['output_bytes'])
PY
cp GOLD35.json "$W/"
cp --update=none GOLD35.img /mnt/c/Users/builder/Desktop/hakios-gold-GOLD35-UI90.img
cmp GOLD35.img /mnt/c/Users/builder/Desktop/hakios-gold-GOLD35-UI90.img
