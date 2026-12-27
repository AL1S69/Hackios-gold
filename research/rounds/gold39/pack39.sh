#!/bin/bash
set -euo pipefail
G=/home/builder/hakios/gold-hakios;W=$(cd "$(dirname "$0")" && pwd);T=$G/gold38pack.oty08j1z;K=$G/${1:?kernel-directory}
BASE=/home/builder/hakios/YukinoXNU/inputs/xiaomi-gold/boot_a.base.img
D=$(mktemp -d "$G/gold39pack.XXXXXXXX");echo "$D";cd "$D"
echo "5ab7c40fe3a395c1491b11d59f2013553e8c157a4d4dab2142ab58fb7a761c63  $T/GOLD38.img" | sha256sum -c -
echo "63e1a3cd53610f5c2bb2b6a4232e931f3bd5b66dd770bda6495bf42e2dccf577  $BASE" | sha256sum -c -
cp "$T"/*.h "$T"/start.S "$T"/link.ld "$T"/build.sh "$K"/mtkloader.c .
python3 - "$W/../scripts/verify-gold14.py" "$T/GOLD38.img" <<'PY'
from pathlib import Path
import sys
s=Path(sys.argv[1]).read_text();exec(s[:s.index('old,android,ref=')]);l,a,e=parse(Path(sys.argv[2]));
for k in ('ramdisk','flashboot'):Path(k+'.apfs').write_bytes(e[k])
PY
python3 - <<'PY'
from pathlib import Path
p=Path('mtkloader.c');s=p.read_text();assert s.count('GOLD38')==2;p.write_text(s.replace('GOLD38','GOLD39'))
PY
LD_LLD=$(command -v ld.lld) bash build.sh -DMENU_DEFAULT_XNU=1 -DXNU_ROOT_EMMC=0 -DXNU_ROOT_SD=1 -DXNU_CORES=7 -DXNU_WATCH_SECONDS=870 -DXNU_WDT_SECONDS=0 -DXNU_RETURN_AFTER='"810"' -DXNU_EXTRA_ARGS='"cpus=7 mali=00 gpu=0 metal=0 gl=1 caenv=OSMESA_SOFTWARE=1 goldvar=0 var_store=0 fbscale=2 fbtrace=1 fbshot=0 fb_hz=90 gold_hz=90 fb_threads=5 fb_queue=3 fb_beat=1 gold_vib=1 gold_keys=1 gold_rtc=1 gold_slots=1 gold_dirty=0 gold_board=6833 gold_wrap=0x10026000 gold_kpd=0x10010000 sb_wallpaper=1 touchscreen=5 gold_hold=1 gold_wake=1 fb_flip=0"' 2>compile.log
python3 "$G/bootchain/pack_xaga.py" --base "$BASE" --android "$BASE" --loader "$D/mtkloader.bin" --kernel "$K/kernel" --ramdisk "$D/ramdisk.apfs" --flashboot "$D/flashboot.apfs" --out "$D/GOLD39.img" --manifest "$D/GOLD39.json" >pack.log
python3 "$W/../scripts/verify-chain.py" GOLD39.img
python3 - "$W/../scripts/verify-gold14.py" "$T/GOLD38.img" "$K" <<'PY'
from pathlib import Path
import sys
s=Path(sys.argv[1]).read_text();exec(s[:s.index('old,android,ref=')]);l,a,e=parse(Path(sys.argv[2]));n,b,f=parse(Path('GOLD39.img'));assert a==b and e['flashboot']==f['flashboot'] and f['kernel']==(Path(sys.argv[3])/'kernel').read_bytes() and f['ramdisk']==Path('ramdisk.apfs').read_bytes()
assert e['kernel']==f['kernel'] and e['ramdisk']==f['ramdisk'] and b'gold_rtc=1 gold_slots=1 gold_dirty=0 gold_board=6833' in n
def args(buf):return buf.split(b'debug=0x8 serial=3 rd=md0 ',1)[1].split(bytes(1),1)[0]
assert args(l).count(b'gold_dirty=1')==1 and args(l).replace(b'gold_dirty=1',b'gold_dirty=0')==args(n)
print('PASS only boot argument change: gold_dirty=1 -> 0')
for m in (b'GOLD39-SDROOT',b'G23 handoff',b'G36 p2 layout NXSB',b'GOLD19b watcher 870s',b'touchscreen=5',b'rd=md0 sd_root=1 gold_sd36=1',b'goldvar=0 var_store=0',b'gold_keys=1',b'gold_vib=1',b'fb_threads=5 fb_queue=3',b'gold_hz=90',b'RAMDisk1',b'loader_return_after=810'):assert m in n,m
assert b'SDF selected=' not in n and b'into DRAM at' not in n
for m in (b'G36 sd0 p2 verified',b'G36 sd0 requests=',b'G38 VIBR level=',b'G38 RTC epoch=',b'G38 unchanged rows=',b'G38 slot=',b'G37 frames=',b'G37 gold: skip',b'G37 output PCM',b'G37 VIBR pulse',b'G35 battery present=',b'G34 keys PMIC=',b'G32 AS cfg=',b'G15 FT3683G',b'gold32_mode'):assert m in f['kernel'],m
assert b'GOLDSD06 session' not in f['kernel'] and b'G27 SD header slot=' not in f['kernel']
m=json.loads(Path('GOLD39.json').read_text());assert not m['device_written'] and m['output_sha256']==hashlib.sha256(Path('GOLD39.img').read_bytes()).hexdigest();print('PASS',m['output_sha256'],m['output_bytes'])
PY
cp GOLD39.json "$W/"
cp --update=none GOLD39.img /mnt/c/Users/builder/Desktop/hakios-gold-GOLD39-SDROOT.img
cmp GOLD39.img /mnt/c/Users/builder/Desktop/hakios-gold-GOLD39-SDROOT.img
