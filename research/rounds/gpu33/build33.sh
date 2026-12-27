#!/bin/bash
set -euo pipefail
G=/home/builder/hakios/gold-hakios;W=$(cd "$(dirname "$0")" && pwd);T=$G/gold32.Foln3T1r;K=$G/gold32k.nAvUhNJ2
BASE=/home/builder/hakios/YukinoXNU/inputs/xiaomi-gold/boot_a.base.img
D=$(mktemp -d "$G/gold33.XXXXXXXX");echo "$D";cd "$D"
echo "a8043b9dcc59c261efef880905eb0655bdd71d0f6593bc2c3371c6ef6bcff1d4  $T/GOLD32.img" | sha256sum -c -
echo "63e1a3cd53610f5c2bb2b6a4232e931f3bd5b66dd770bda6495bf42e2dccf577  $BASE" | sha256sum -c -
cp "$T"/*.h "$T"/start.S "$T"/link.ld "$T"/build.sh "$T"/mtkloader.c .
cp -a "$T/root" root
python3 "$W/mesa33.py"
python3 - <<'PY'
from pathlib import Path
p=Path('mtkloader.c');s=p.read_text();assert 'GOLD32-SDF' in s;p.write_text(s.replace('GOLD32','GOLD33'))
PY
LD_LLD=$(command -v ld.lld) bash build.sh -DMENU_DEFAULT_XNU=1 -DXNU_ROOT_EMMC=0 -DXNU_ROOT_SD=0 -DXNU_CORES=7 -DXNU_WATCH_SECONDS=870 -DXNU_WDT_SECONDS=0 -DXNU_RETURN_AFTER='"600"' -DXNU_EXTRA_ARGS='"cpus=7 mali=00 gpu=0 metal=0 gl=1 caenv=OSMESA_SOFTWARE=1 goldvar=0 var_store=0 fbscale=2 fbtrace=8 fbshot=5 fbshot_w=36 fbshot_every=60 touchscreen=5 gold_hold=1 gold_wake=1 fb_flip=0"' 2>compile.log
python3 "$G/tools/apfs/mkapfs.py" -z --plain fw -o root.apfs redwood=root
for f in bin/gl_test lib/libOSMesa.8.dylib lib/libredwood.dylib sbin/init etc/rc.jobs;do python3 "$G/tools/apfs/apfs.py" cat root.apfs "/$f" | cmp - "root/$f";done
python3 "$G/bootchain/pack_xaga.py" --base "$BASE" --android "$BASE" --loader "$D/mtkloader.bin" --kernel "$K/kernel" --ramdisk "$D/root.apfs" --flashboot "$G/userland/boot.apfs" --out "$D/GOLD33.img" --manifest "$D/GOLD33.json" >pack.log
python3 "$W/../scripts/verify-chain.py" GOLD33.img
python3 - "$W/../scripts/verify-gold14.py" "$T/GOLD32.img" <<'PY'
from pathlib import Path
import sys
s=Path(sys.argv[1]).read_text();exec(s[:s.index('old,android,ref=')]);l,a,e=parse(Path(sys.argv[2]));n,b,f=parse(Path('GOLD33.img'));assert a==b and e['flashboot']==f['flashboot'] and b'G32 AS cfg=' in f['kernel'] and b'gold32_mode' in f['kernel'] and b'G15 FT3683G' in f['kernel'] and f['ramdisk']==Path('root.apfs').read_bytes()
for m in (b'GOLD33-SDF',b'G23 handoff',b'SDF selected=',b'GOLD19b watcher 870s',b'touchscreen=5',b'goldvar=0 var_store=0',b'G31 GPU only'):assert m in n,m
assert b'G27 SD layout valid' not in n and b'G31 mode=' in Path('root/bin/gl_test').read_bytes() and b'G31 draw flags=' in Path('root/lib/libOSMesa.8.dylib').read_bytes()
assert b'G32 RGB verified twice' in Path('root/bin/gl_test').read_bytes() and b'G32 mode=' in Path('root/lib/libOSMesa.8.dylib').read_bytes() and b'G32 desktop' in Path('root/lib/libredwood.dylib').read_bytes()
assert e['kernel']==f['kernel']
old=Path(sys.argv[2]).parent;changed=[str(p) for p in Path('root').rglob('*') if p.is_file() and not p.is_symlink() and p.read_bytes()!=(old/p).read_bytes()];assert changed==['root/lib/libOSMesa.8.dylib'],changed
assert n.split(b'debug=0x8 serial=3 rd=md0 ',1)[1].split(bytes(1),1)[0]==l.split(b'debug=0x8 serial=3 rd=md0 ',1)[1].split(bytes(1),1)[0]
print('Only userland change:',changed)
m=json.loads(Path('GOLD33.json').read_text());assert not m['device_written'] and m['output_sha256']==hashlib.sha256(Path('GOLD33.img').read_bytes()).hexdigest();print('PASS',m['output_sha256'],m['output_bytes'])
PY
cp GOLD33.json "$W/"
cp --update=none GOLD33.img /mnt/c/Users/builder/Desktop/hakios-gold-GOLD33-GPU.img
cmp GOLD33.img /mnt/c/Users/builder/Desktop/hakios-gold-GOLD33-GPU.img
