#!/bin/bash
set -euo pipefail
G=/home/builder/hakios/gold-hakios
W=$(cd "$(dirname "$0")" && pwd); T=$G/gold25pack.CgMu7bXN; K=$G/gold24.lnPZQI2j; V=$G/gold26.mr4lulud
BASE=/home/builder/hakios/YukinoXNU/inputs/xiaomi-gold/boot_a.base.img
D=$(mktemp -d "$G/gold26pack.XXXXXXXX"); echo "$D";cd "$D"
check(){ echo "$1  $2" | sha256sum -c -; }
check 5bf387ea34c58c788bf6d31f7fba189d971bacc3ba9af5dc5421169f69aaded8 "$T/GOLD25.img"
check 63e1a3cd53610f5c2bb2b6a4232e931f3bd5b66dd770bda6495bf42e2dccf577 "$BASE"
check 7ea19fd993bd2d16ca136fa6fe376e469f10fc63b8ea5272390f8fa26dd49850 "$V/libOSMesa.8.dylib"
cp "$T"/*.h "$T"/start.S "$T"/link.ld "$T"/build.sh "$T"/mtkloader.c .
cp -a "$T/root" root
cmp mtkloader.c "$W/mtkloader.c"
python3 - <<'PY'
from pathlib import Path
p=Path('mtkloader.c');s=p.read_text();assert 'GOLD25-SDF' in s;p.write_text(s.replace('GOLD25','GOLD26'))
PY
install -m755 "$V/libOSMesa.8.dylib" "$V/libredwood.dylib" root/lib/
install -m755 "$V/gl_test" root/bin/
LD_LLD=$(command -v ld.lld) bash build.sh -DMENU_DEFAULT_XNU=1 -DXNU_ROOT_EMMC=0 -DXNU_ROOT_SD=0 -DXNU_CORES=7 -DXNU_WATCH_SECONDS=870 -DXNU_WDT_SECONDS=0 -DXNU_RETURN_AFTER='"600"' -DXNU_EXTRA_ARGS='"cpus=7 mali=00 gpu=0 metal=0 gl=1 caenv=OSMESA_SOFTWARE=1 fbscale=2 fbtrace=8 fbshot=5 fbshot_w=36 fbshot_every=60 touchscreen=5 gold_hold=1 gold_wake=1 fb_flip=0"' 2>compile.log || { cp compile.log "$W/compile.log";exit 1; }
python3 "$G/tools/apfs/mkapfs.py" -z --plain fw -o root.apfs redwood=root
for f in bin/gl_test lib/libOSMesa.8.dylib lib/libredwood.dylib lib/libredwood-sb.dylib lib/libredwood-gl.dylib sbin/init etc/var.skel etc/rc.jobs;do python3 "$G/tools/apfs/apfs.py" cat root.apfs "/$f" | cmp - "root/$f";done
python3 "$G/bootchain/pack_xaga.py" --base "$BASE" --android "$BASE" --loader "$D/mtkloader.bin" --kernel "$K/kernel" --ramdisk "$D/root.apfs" --flashboot "$G/userland/boot.apfs" --out "$D/GOLD26.img" --manifest "$D/GOLD26.json" >pack.log
python3 "$W/../scripts/verify-chain.py" GOLD26.img
python3 - "$W/../scripts/verify-gold14.py" "$T/GOLD25.img" <<'PY'
from pathlib import Path
import sys
s=Path(sys.argv[1]).read_text();exec(s[:s.index('old,android,ref=')]);t=Path(sys.argv[2]);l,a,e=parse(t);n,b,f=parse(Path('GOLD26.img'));assert a==b and e['flashboot']==f['flashboot'] and f['ramdisk']==Path('root.apfs').read_bytes() and f['kernel']==e['kernel']
args=lambda x:x.split(b'debug=0x8 serial=3 rd=md0 ',1)[1].split(b'\0',1)[0]
assert args(l)==args(n)
for m in (b'GOLD26-SDF',b'G23 handoff',b'SDF selected=',b'GOLD19b watcher 870s',b'touchscreen=5',b'mali=00',b'OSMESA_SOFTWARE=1'):assert m in n,m
changed={str(p) for p in Path('root').rglob('*') if p.is_file() and not p.is_symlink() and p.read_bytes()!=(t.parent/p).read_bytes()};print(changed);assert changed=={'root/bin/gl_test','root/lib/libredwood.dylib','root/lib/libOSMesa.8.dylib'}
for p in ('root/bin/gl_test','root/lib/libredwood.dylib'):assert b'linear,nocache,noafbc,nocrc' in Path(p).read_bytes()
m=json.loads(Path('GOLD26.json').read_text());assert not m['device_written'] and m['output_sha256']==hashlib.sha256(Path('GOLD26.img').read_bytes()).hexdigest();print('PASS',m['output_sha256'],m['output_bytes'])
PY
cp GOLD26.json "$W/"
cp --update=none GOLD26.img /mnt/c/Users/builder/Desktop/hakios-gold-GOLD26-G57-SDF.img
cmp GOLD26.img /mnt/c/Users/builder/Desktop/hakios-gold-GOLD26-G57-SDF.img
