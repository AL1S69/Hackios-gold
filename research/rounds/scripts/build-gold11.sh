#!/bin/bash
set -euo pipefail
G=/home/builder/hakios/gold-hakios
W=$(cd "$(dirname "$0")/.." && pwd)
T=$G/gold10.JEAiSOj6
D=$(mktemp -d "$G/gold11.XXXXXXXX")
echo "$D"
SRC=/mnt/c/Users/builder/Desktop/hakios-gold-sdlog-GOLDSD06-test.img
BASE=/home/builder/hakios/YukinoXNU/inputs/xiaomi-gold/boot_a.base.img
check(){ echo "$1  $2" | sha256sum -c -; }
check 7d567ee1f6e5cb4a64a083d20723e28d528848b11ec5e1384daf4c366c04265f "$SRC"
check 63e1a3cd53610f5c2bb2b6a4232e931f3bd5b66dd770bda6495bf42e2dccf577 "$BASE"
cd "$D"
cp "$T"/*.h "$T"/start.S "$T"/link.ld "$T"/build.sh "$T"/mtkloader.c "$T"/kernel .
check ec0cd6157515f3299ba924b5f423862da9fb48e33d237040cc7078b1171ad09b kernel
cp "$G/userland/root.apfs" .
for f in lib/libredwood.dylib lib/libredwood-gl.dylib lib/libOSMesa.8.dylib sbin/init etc/inject.conf etc/rc; do
 python3 "$G/tools/apfs/apfs.py" cat root.apfs "/$f" | cmp - "$G/userland/root/$f"
done
python3 "$W/scripts/gold11.py"
for f in mtkloader.c sd.h; do diff -u "$T/$f" "$f" >>gold11.patch || test $? = 1; done
cp gold11.patch "$W/gold11/"
LD_LLD=$(command -v ld.lld) bash build.sh -DMENU_DEFAULT_XNU=1 -DXNU_ROOT_EMMC=0 -DXNU_ROOT_SD=0 -DXNU_CORES=7 -DXNU_WATCH_SECONDS=540 -DXNU_WDT_SECONDS=0 -DXNU_RETURN_AFTER='"510"' -DXNU_EXTRA_ARGS='"cpus=7 mali=0 gpu=0 metal=0 gl=1 caenv=GALLIUM_DRIVER=softpipe caenv=LIBGL_ALWAYS_SOFTWARE=1 fbscale=2 fbtrace=8 fbshot=5 fbshot_every=30 touchscreen=4"'
python3 "$G/bootchain/pack_xaga.py" --base "$BASE" --android "$BASE" --loader "$D/mtkloader.bin" --kernel "$D/kernel" --ramdisk "$D/root.apfs" --flashboot "$G/userland/boot.apfs" --out "$D/GOLD11.img" --manifest "$D/GOLD11.json" >pack.log
python3 "$W/scripts/verify-chain.py" GOLD11.img
python3 "$W/scripts/verify-gold11.py" "$SRC" GOLD11.img
cp GOLD11.json "$W/gold11/"
sha256sum GOLD11.img
