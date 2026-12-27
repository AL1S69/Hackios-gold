#!/bin/bash
set -euo pipefail
G=/home/builder/hakios/gold-hakios
W=$(cd "$(dirname "$0")/.." && pwd)
T=$G/gold11.EhnKakzd
B=$G/gold11b.qfZ4FCBK
D=$(mktemp -d "$G/gold12.XXXXXXXX")
echo "$D"
cd "$D"
A=$G/tools/apfs/apfs.py
BASE=/home/builder/hakios/YukinoXNU/inputs/xiaomi-gold/boot_a.base.img
OLD=$W/gold-userland/root.apfs
check(){ echo "$1  $2" | sha256sum -c -; }
check 2d81ff9b1b1a03c50f56408ce1a34df1bf5dba126c4b87ed39d195f14b4441e2 "$B/GOLD11b.img"
check 86007403b76b1f812a35b10b359258570526c3268a0e2dd659f93f29d68271a4 "$OLD"
check 63e1a3cd53610f5c2bb2b6a4232e931f3bd5b66dd770bda6495bf42e2dccf577 "$BASE"
cp -a "$B/root" root
cp "$T"/*.h "$T"/start.S "$T"/link.ld "$T"/build.sh "$T"/mtkloader.c "$T"/kernel .
check ec0cd6157515f3299ba924b5f423862da9fb48e33d237040cc7078b1171ad09b kernel
M=var/mobile/Library/Preferences/com.apple.migration.plist
[ ! -L "root/$M" ]
python3 "$A" cat "$OLD" "/$M" > "root/$M"
python3 - <<'PY'
from pathlib import Path
import plistlib
p=Path('mtkloader.c');s=p.read_text().replace('GOLD11','GOLD12')
for a,b in [('XNU_WATCH_SECONDS == 540','XNU_WATCH_SECONDS == 870'),('gold_elapsed() < 555','gold_elapsed() < 885'),('watcher 540s','watcher 870s'),('gold_elapsed() >= 510','gold_elapsed() >= 840'),('gold_elapsed() < 510','gold_elapsed() < 840'),('elapsed >= 510','elapsed >= 840'),('return target 510s','return by 840s'),('placeholder 510','placeholder 600'),('unsigned left = 510 - (unsigned)elapsed;', 'unsigned left = 840 - (unsigned)elapsed;\n\tif (left > 600) left = 600;')]:
 assert a in s,a
 s=s.replace(a,b)
assert 'GOLD12 SD 4-bit reference matched' in s
p.write_text(s)
d=plistlib.loads(Path('root/var/mobile/Library/Preferences/com.apple.migration.plist').read_bytes());assert d['LastSystemVersion']==d['DMLastMigrationResults']['buildVersion']=='20F66'
PY
diff -u "$T/mtkloader.c" mtkloader.c >gold12.patch || test $? = 1
cp gold12.patch "$W/gold11/"
python3 "$G/tools/apfs/mkapfs.py" -z --plain fw -o root.apfs redwood=root
python3 "$A" cat root.apfs "/$M" | cmp - "root/$M"
for f in etc/var.skel lib/libredwood.dylib lib/libredwood-gl.dylib lib/libOSMesa.8.dylib sbin/init etc/inject.conf etc/rc; do
 python3 "$A" cat root.apfs "/$f" > current
 python3 "$A" cat "$B/root.apfs" "/$f" | cmp - current
done
LD_LLD=$(command -v ld.lld) bash build.sh -DMENU_DEFAULT_XNU=1 -DXNU_ROOT_EMMC=0 -DXNU_ROOT_SD=0 -DXNU_CORES=7 -DXNU_WATCH_SECONDS=870 -DXNU_WDT_SECONDS=0 -DXNU_RETURN_AFTER='"600"' -DXNU_EXTRA_ARGS='"cpus=7 mali=0 gpu=0 metal=0 gl=1 caenv=GALLIUM_DRIVER=softpipe caenv=LIBGL_ALWAYS_SOFTWARE=1 fbscale=2 fbtrace=8 fbshot=5 fbshot_w=36 fbshot_every=60 touchscreen=4"'
python3 "$G/bootchain/pack_xaga.py" --base "$BASE" --android "$BASE" --loader "$D/mtkloader.bin" --kernel "$D/kernel" --ramdisk "$D/root.apfs" --flashboot "$G/userland/boot.apfs" --out "$D/GOLD12.img" --manifest "$D/GOLD12.json" >pack.log
python3 "$W/scripts/verify-chain.py" GOLD12.img
python3 - "$W/scripts/verify-gold11.py" "$B/GOLD11b.img" <<'PY'
import sys,pathlib
v=pathlib.Path(sys.argv[1]).read_text().replace('GOLD11','GOLD12').replace('540s','870s').replace('fbshot_every=30','fbshot_w=36 fbshot_every=60').replace('after=510','after=600');sys.argv=['verify',sys.argv[2],'GOLD12.img'];exec(v)
PY
cp GOLD12.json "$W/gold11/"
sha256sum GOLD12.img
