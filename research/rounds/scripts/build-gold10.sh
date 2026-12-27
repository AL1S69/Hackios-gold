#!/bin/bash
set -euo pipefail
G=/home/builder/hakios/gold-hakios
W=$(cd "$(dirname "$0")/.." && pwd)
D=$(mktemp -d "$G/gold10.XXXXXXXX")
echo "$D"
SRC=/mnt/c/Users/builder/Desktop/hakios-gold-sdlog-GOLDSD06-test.img
BASE=/home/builder/hakios/YukinoXNU/inputs/xiaomi-gold/boot_a.base.img
check(){ echo "$1  $2" | sha256sum -c -; }
check 7d567ee1f6e5cb4a64a083d20723e28d528848b11ec5e1384daf4c366c04265f "$SRC"
check 63e1a3cd53610f5c2bb2b6a4232e931f3bd5b66dd770bda6495bf42e2dccf577 "$BASE"
python3 "$W/scripts/extract-kernel-from-golssd06.py" "$SRC" "$D/kernel"
cp -a "$G/mtkloader/." "$D/"
cd "$D"
python3 "$W/scripts/gold-budget.py" mtkloader.c
diff -u "$G/mtkloader/mtkloader.c" mtkloader.c > gold10.patch || test $? = 1
LD_LLD=$(command -v ld.lld) ./build.sh -DMENU_DEFAULT_XNU=1 -DXNU_ROOT_EMMC=0 -DXNU_ROOT_SD=0 -DXNU_CORES=7 -DXNU_WATCH_SECONDS=540 -DXNU_WDT_SECONDS=0 -DXNU_RETURN_AFTER='"510"' -DXNU_EXTRA_ARGS='"cpus=7 mali=0 touchscreen=4"'
IMG=$D/GOLD10.img
python3 "$G/bootchain/pack_xaga.py" --base "$BASE" --android "$BASE" --loader "$D/mtkloader.bin" --kernel "$D/kernel" --ramdisk "$W/gold-userland/root.apfs" --flashboot "$G/userland/boot.apfs" --out "$IMG" --manifest "$D/GOLD10.json" >pack.log
python3 "$W/scripts/verify-chain.py" "$IMG"
python3 "$W/scripts/verify-gold10.py" "$SRC" "$IMG"
cp GOLD10.json gold10.patch "$W/logs/"
cp -n "$IMG" /mnt/c/Users/builder/Desktop/hakios-gold-GOLD10-SD-RAM.img
cmp "$IMG" /mnt/c/Users/builder/Desktop/hakios-gold-GOLD10-SD-RAM.img
sha256sum "$IMG"
