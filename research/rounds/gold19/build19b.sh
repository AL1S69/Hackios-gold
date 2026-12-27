#!/bin/bash
set -euo pipefail
G=/home/builder/hakios/gold-hakios
W=$(cd "$(dirname "$0")" && pwd)
T=$G/gold19.DyqhuC0H
BASE=/home/builder/hakios/YukinoXNU/inputs/xiaomi-gold/boot_a.base.img
D=$(mktemp -d "$G/gold19b.XXXXXXXX");echo "$D";cd "$D"
echo "f32904b14f92b223aad99f02aef79b3be187f367ecdfe0cc06734aff546eea7a  $T/GOLD19.img" | sha256sum -c -
echo "63e1a3cd53610f5c2bb2b6a4232e931f3bd5b66dd770bda6495bf42e2dccf577  $BASE" | sha256sum -c -
cp "$T"/*.h "$T"/start.S "$T"/link.ld "$T"/build.sh "$T"/mtkloader.c "$W/test19.c" .
cmp gpu19.h "$W/gpu19.h"
python3 "$W/build19b.py"
cp way.patch "$W/"
clang -Wall -Wextra -Werror -Wno-unused-function test19.c -o test19b
./test19b
LD_LLD=$(command -v ld.lld) bash build.sh -DMENU_DEFAULT_XNU=1 -DXNU_ROOT_EMMC=0 -DXNU_ROOT_SD=0 -DXNU_CORES=7 -DXNU_WATCH_SECONDS=870 -DXNU_WDT_SECONDS=0 -DXNU_RETURN_AFTER='"600"' -DXNU_EXTRA_ARGS='"cpus=7 mali=0 gpu=0 metal=0 gl=1 caenv=GALLIUM_DRIVER=softpipe caenv=LIBGL_ALWAYS_SOFTWARE=1 caenv=OSMESA_SOFTWARE=1 fbscale=2 fbtrace=8 fbshot=5 fbshot_w=36 fbshot_every=60 touchscreen=5 gold_hold=1 gold_wake=1 fb_flip=0"'
python3 "$G/bootchain/pack_xaga.py" --base "$BASE" --android "$BASE" --loader "$D/mtkloader.bin" --kernel "$G/gold15.KMz0REmT/kernel" --ramdisk "$T/root.apfs" --flashboot "$G/userland/boot.apfs" --out "$D/GOLD19b.img" --manifest "$D/GOLD19b.json" >pack.log
python3 "$W/../scripts/verify-chain.py" GOLD19b.img
python3 - "$W/../scripts/verify-gold14.py" "$T/GOLD19.img" <<'PY'
from pathlib import Path
import sys
s=Path(sys.argv[1]).read_text();exec(s[:s.index('old,android,ref=')]);l,a,e=parse(Path(sys.argv[2]));n,b,f=parse(Path('GOLD19b.img'));assert a==b and e==f
args=lambda x:x.split(b'debug=0x8 serial=3 rd=md0 ',1)[1].split(b'\0',1)[0]
assert args(l)==args(n) and b'OSMESA_SOFTWARE=1' in args(n)
for m in (b'GOLD19b watcher 870s',b'G19 GPU_ID=',b'G19b WAY off=',b'G19b final WAY=',b'G19b PWR_CON=',b'G19 state uncertain',b'GOLD19b VTP'):assert m in n,m
m=json.loads(Path('GOLD19b.json').read_text());assert not m['device_written'] and m['output_sha256']==hashlib.sha256(Path('GOLD19b.img').read_bytes()).hexdigest();print('PASS',m['output_sha256'],m['output_bytes'])
PY
cp GOLD19b.json "$W/"
