#!/bin/bash
# Diagnostic only: restore the proven var template in a private build tree.
set -euo pipefail
G=/home/builder/hakios/gold-hakios
W=$(cd "$(dirname "$0")/.." && pwd)
T=$G/gold11.EhnKakzd
D=$(mktemp -d "$G/gold11b.XXXXXXXX")
echo "$D"
cd "$D"
BASE=/home/builder/hakios/YukinoXNU/inputs/xiaomi-gold/boot_a.base.img
A=$G/tools/apfs/apfs.py
OLD=$W/gold-userland/root.apfs
SRC=/mnt/c/Users/builder/Desktop/hakios-gold-sdlog-GOLDSD06-test.img
check(){ echo "$1  $2" | sha256sum -c -; }
check d474adea412f1ad5f7251415b6459d2053fd97b3e79dcd7924a34ad7c6da1a29 "$T/GOLD11.img"
check 86007403b76b1f812a35b10b359258570526c3268a0e2dd659f93f29d68271a4 "$OLD"
check 63e1a3cd53610f5c2bb2b6a4232e931f3bd5b66dd770bda6495bf42e2dccf577 "$BASE"
cp -a "$G/userland/root" root
python3 "$A" cat "$OLD" /etc/var.skel > template
python3 "$A" cat "$T/root.apfs" /etc/var.skel > previous
python3 - <<'PY'
from pathlib import Path
s=Path('template').read_bytes(); old=Path('previous').read_bytes()
print('truncated GOLD11 final record:',old[:16383].splitlines()[-1]); assert old[:16383].endswith(b'/pri')
assert len(s)==5876 and s.endswith(b'\n') and b'\0' not in s
entries=[l.split('\t') for l in s.decode().splitlines()]; dirs={r[4] for r in entries if r[0]=='d'}
assert {'/private/var/mobile','/private/var/mobile/Library','/private/var/containers','/private/var/root'}<=dirs
for r in entries:
 if r[0]=='f':
  assert Path('root'+r[5]).is_file(),r
print('template validated',len(dirs),'dirs',sum(r[0]=='f' for r in entries),'files')
assert not Path('root/etc/var.skel').is_symlink()
Path('root/etc/var.skel').write_bytes(s)
PY
python3 "$G/tools/apfs/mkapfs.py" -z --plain fw -o root.apfs redwood=root
python3 "$A" cat root.apfs /etc/var.skel | cmp - template
for f in lib/libredwood.dylib lib/libredwood-gl.dylib lib/libOSMesa.8.dylib sbin/init etc/inject.conf etc/rc; do
 python3 "$A" cat root.apfs "/$f" > current
 python3 "$A" cat "$T/root.apfs" "/$f" | cmp - current
done
python3 "$G/bootchain/pack_xaga.py" --base "$BASE" --android "$BASE" --loader "$T/mtkloader.bin" --kernel "$T/kernel" --ramdisk "$D/root.apfs" --flashboot "$G/userland/boot.apfs" --out "$D/GOLD11b.img" --manifest "$D/GOLD11b.json" >pack.log
python3 "$W/scripts/verify-chain.py" GOLD11b.img
python3 "$W/scripts/verify-gold11.py" "$SRC" GOLD11b.img
cp GOLD11b.json "$W/gold11/"
sha256sum GOLD11b.img
