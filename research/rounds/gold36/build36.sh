#!/bin/bash
set -euo pipefail
G=/home/builder/hakios/gold-hakios;W=$(cd "$(dirname "$0")" && pwd);T=$G/gold35pack.BQR2ZHG8;K=$G/gold36k.2U4o8wvn
BASE=/home/builder/hakios/YukinoXNU/inputs/xiaomi-gold/boot_a.base.img
D=$(mktemp -d "$G/gold36pack.XXXXXXXX");echo "$D";cd "$D"
echo "80c22a0609af0e220998c4323e8f1539628abb67257a922a0266bc98f1d32113  $T/GOLD35.img" | sha256sum -c -
echo "63e1a3cd53610f5c2bb2b6a4232e931f3bd5b66dd770bda6495bf42e2dccf577  $BASE" | sha256sum -c -
cp "$T"/*.h "$T"/start.S "$T"/link.ld "$T"/build.sh "$K"/mtkloader.c .
python3 "$W/check36.py" "$K"
LD_LLD=$(command -v ld.lld) bash build.sh -DMENU_DEFAULT_XNU=1 -DXNU_ROOT_EMMC=0 -DXNU_ROOT_SD=1 -DXNU_CORES=7 -DXNU_WATCH_SECONDS=870 -DXNU_WDT_SECONDS=0 -DXNU_RETURN_AFTER='"810"' -DXNU_EXTRA_ARGS='"cpus=7 mali=00 gpu=0 metal=0 gl=1 caenv=OSMESA_SOFTWARE=1 goldvar=0 var_store=0 fbscale=2 fbtrace=1 fbshot=0 fb_hz=90 gold_hz=90 fb_threads=5 fb_queue=3 fb_beat=1 gold_keys=1 sb_wallpaper=1 touchscreen=5 gold_hold=1 gold_wake=1 fb_flip=0"' 2>compile.log
python3 "$G/bootchain/pack_xaga.py" --base "$BASE" --android "$BASE" --loader "$D/mtkloader.bin" --kernel "$K/kernel" --ramdisk "$T/root.apfs" --flashboot "$G/userland/boot.apfs" --out "$D/GOLD36.img" --manifest "$D/GOLD36.json" >pack.log
python3 "$W/../scripts/verify-chain.py" GOLD36.img
python3 - "$W/../scripts/verify-gold14.py" "$T/GOLD35.img" "$K" <<'PY'
from pathlib import Path
import sys
s=Path(sys.argv[1]).read_text();exec(s[:s.index('old,android,ref=')]);l,a,e=parse(Path(sys.argv[2]));n,b,f=parse(Path('GOLD36.img'));assert a==b and e['flashboot']==f['flashboot'] and f['kernel']==(Path(sys.argv[3])/'kernel').read_bytes() and f['ramdisk']==(Path(sys.argv[2]).parent/'root.apfs').read_bytes()
assert e['ramdisk']==f['ramdisk']
for m in (b'GOLD36-SDROOT',b'G23 handoff',b'G36 p2 layout NXSB',b'GOLD19b watcher 870s',b'touchscreen=5',b'rd=md0 sd_root=1 gold_sd36=1',b'goldvar=0 var_store=0',b'gold_keys=1',b'gold_hz=90',b'RAMDisk1',b'loader_return_after=810'):assert m in n,m
assert b'SDF selected=' not in n and b'into DRAM at' not in n
for m in (b'G36 sd0 p2 verified',b'G36 sd0 requests=',b'G35 frames=',b'G35 battery present=',b'G34 keys PMIC=',b'G32 AS cfg=',b'G15 FT3683G',b'gold32_mode'):assert m in f['kernel'],m
assert b'GOLDSD06 session' not in f['kernel'] and b'G27 SD header slot=' not in f['kernel']
m=json.loads(Path('GOLD36.json').read_text());assert not m['device_written'] and m['output_sha256']==hashlib.sha256(Path('GOLD36.img').read_bytes()).hexdigest();print('PASS',m['output_sha256'],m['output_bytes'])
PY
cp GOLD36.json "$W/"
cp --update=none GOLD36.img /mnt/c/Users/builder/Desktop/hakios-gold-GOLD36-SDROOT.img
cmp GOLD36.img /mnt/c/Users/builder/Desktop/hakios-gold-GOLD36-SDROOT.img
