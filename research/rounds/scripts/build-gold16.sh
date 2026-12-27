#!/bin/bash
set -euo pipefail
G=/home/builder/hakios/gold-hakios
W=$(cd "$(dirname "$0")/../gold16" && pwd)
T=$G/gold15.KMz0REmT
BASE=/home/builder/hakios/YukinoXNU/inputs/xiaomi-gold/boot_a.base.img
D=$(mktemp -d "$G/gold16.XXXXXXXX");echo "$D";cd "$D"
echo "5166569579e80278cb7cdcabab934dad28ac555ce1b4c37a7568f61949bbba68  $W/GOLD15.img" | sha256sum -c -
echo "63e1a3cd53610f5c2bb2b6a4232e931f3bd5b66dd770bda6495bf42e2dccf577  $BASE" | sha256sum -c -
cp "$T"/*.h "$T"/start.S "$T"/link.ld "$T"/build.sh "$T"/mtkloader.c "$W/gold16_probe.h" .
cmp mtkloader.c "$W/mtkloader.c"
clang -Wall -Wextra -Werror "$W/test_gpu.c" -o test_gpu
./test_gpu
python3 - <<'PY'
from pathlib import Path
p=Path('mtkloader.c');s=p.read_text().replace('GOLD15 ','GOLD16 ')
a='static void __attribute__((noreturn)) run_xnu(void)';b='uint64_t sys_size = load_system_from_sd();';c='uint64_t sys_pa = sys_size ? SYSTEM_PA : 0;'
for k in [a,b,c]:assert s.count(k)==1,k
s=s.replace(a,'#include "gold16_probe.h"\n\n'+a).replace(b,'g16_probe("before SD");\n\t'+b).replace(c,'g16_probe("after SD");\n\t'+c)
p.write_text(s)
PY
diff -u "$T/mtkloader.c" mtkloader.c > "$W/loader16.patch" || test $? = 1
LD_LLD=$(command -v ld.lld) bash build.sh -DMENU_DEFAULT_XNU=1 -DXNU_ROOT_EMMC=0 -DXNU_ROOT_SD=0 -DXNU_CORES=7 -DXNU_WATCH_SECONDS=870 -DXNU_WDT_SECONDS=0 -DXNU_RETURN_AFTER='"600"' -DXNU_EXTRA_ARGS='"cpus=7 mali=0 gpu=0 metal=0 gl=1 caenv=GALLIUM_DRIVER=softpipe caenv=LIBGL_ALWAYS_SOFTWARE=1 fbscale=2 fbtrace=8 fbshot=5 fbshot_w=36 fbshot_every=60 touchscreen=5 gold_hold=1 gold_wake=1 fb_flip=0"'
python3 "$G/bootchain/pack_xaga.py" --base "$BASE" --android "$BASE" --loader "$D/mtkloader.bin" --kernel "$T/kernel" --ramdisk "$T/root.apfs" --flashboot "$G/userland/boot.apfs" --out "$D/GOLD16.img" --manifest "$D/GOLD16.json" >pack.log
python3 "$W/../scripts/verify-chain.py" GOLD16.img
python3 - "$W/../scripts/verify-gold14.py" "$W/GOLD15.img" <<'PY'
from pathlib import Path
import sys
s=Path(sys.argv[1]).read_text();exec(s[:s.index('old,android,ref=')]);l,a,e=parse(Path(sys.argv[2]));n,b,f=parse(Path('GOLD16.img'));assert a==b and e==f
args=lambda x:x.split(b'debug=0x8 serial=3 rd=md0 ',1)[1].split(b'\0',1)[0]
assert args(l)==args(n) and b'mali=0' in args(n) and b'touchscreen=5' in args(n)
for m in (b'GOLD16 watcher 870s',b'G16 SKIP GPU mask=',b'G16 GPU_ID=',b'before SD',b'after SD',b'GOLD16 VTP'):assert m in n,m
m=json.loads(Path('GOLD16.json').read_text());assert not m['device_written'] and m['output_sha256']==hashlib.sha256(Path('GOLD16.img').read_bytes()).hexdigest();print('PASS unchanged Android, kernel, md1, flashboot and boot args',m['output_sha256'],m['output_bytes'])
PY
cp GOLD16.json "$W/"
