#!/bin/bash
set -euo pipefail
G=/home/builder/hakios/gold-hakios
W=$(cd "$(dirname "$0")" && pwd)
T=$G/gold20.8JOCa3UY
BASE=/home/builder/hakios/YukinoXNU/inputs/xiaomi-gold/boot_a.base.img
D=$(mktemp -d "$G/gold21.XXXXXXXX");echo "$D";cd "$D"
echo "f78658a697d80dab14e2b41063809d7a43d203146bbe230e304c642795c372e8  $T/GOLD20.img" | sha256sum -c -
echo "63e1a3cd53610f5c2bb2b6a4232e931f3bd5b66dd770bda6495bf42e2dccf577  $BASE" | sha256sum -c -
cp "$T"/*.h "$T"/start.S "$T"/link.ld "$T"/build.sh "$T"/mtkloader.c "$W/frag21.h" .
cmp gpu19.h "$W/gpu19.h"
python3 "$W/patch21.py" "$W"
clang -O2 -Wall -Wextra -Werror test21.c -o test21
./test21
LD_LLD=$(command -v ld.lld) bash build.sh -DMENU_DEFAULT_XNU=1 -DXNU_ROOT_EMMC=0 -DXNU_ROOT_SD=0 -DXNU_CORES=7 -DXNU_WATCH_SECONDS=60 -DXNU_WDT_SECONDS=0 -DXNU_RETURN_AFTER='"0"' -DXNU_EXTRA_ARGS='"cpus=7 mali=0"' 2>compile.log || { cp compile.log "$W/compile.log";exit 1; }
python3 "$G/bootchain/pack_xaga.py" --base "$BASE" --android "$BASE" --loader "$D/mtkloader.bin" --kernel "$G/gold15.KMz0REmT/kernel" --ramdisk "$G/gold19.DyqhuC0H/root.apfs" --flashboot "$G/userland/boot.apfs" --out "$D/GOLD21.img" --manifest "$D/GOLD21.json" >pack.log
python3 "$W/../scripts/verify-chain.py" GOLD21.img
python3 - "$W/../scripts/verify-gold14.py" "$T/GOLD20.img" <<'PY'
from pathlib import Path
import sys
s=Path(sys.argv[1]).read_text();exec(s[:s.index('old,android,ref=')]);l,a,e=parse(Path(sys.argv[2]));n,b,f=parse(Path('GOLD21.img'));assert a==b and e==f
for m in (b'GOLD21 watcher 60s',b'G19 GPU_ID=',b'G20 PASS isolated writeback',b'G21 JS0 tile=',b'G21 end; reset to Android',b'G21 PASS JS0 RGBA8',b'G21 FAIL fragment'):assert m in n,m
assert b'Jumping to XNU' not in n and b'SDF selected=' not in n
m=json.loads(Path('GOLD21.json').read_text());assert not m['device_written'] and m['output_sha256']==hashlib.sha256(Path('GOLD21.img').read_bytes()).hexdigest();print('PASS',m['output_sha256'],m['output_bytes'])
PY
cp GOLD21.json "$W/"
