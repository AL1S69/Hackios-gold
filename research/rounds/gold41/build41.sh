#!/bin/bash
set -euo pipefail
G=/home/builder/hakios/gold-hakios;W=$(cd "$(dirname "$0")" && pwd);T=$G/gold40pack.jmBweBP4;K=$G/${1:?kernel-directory}
BASE=/home/builder/hakios/YukinoXNU/inputs/xiaomi-gold/boot_a.base.img
D=$(mktemp -d "$G/gold41pack.XXXXXXXX");echo "$D";cd "$D"
echo "25bce3c371943ac88d2198c4c906b4b406feef0ee29e97d4de0332cebcb362aa  $T/GOLD40.img" | sha256sum -c -
echo "63e1a3cd53610f5c2bb2b6a4232e931f3bd5b66dd770bda6495bf42e2dccf577  $BASE" | sha256sum -c -
cp "$T"/*.h "$T"/start.S "$T"/link.ld "$T"/build.sh "$K"/mtkloader.c "$K"/live-inject.c "$K"/inject_sb.c .
cp -a "$G/gold38pack.oty08j1z/root" root
CL=(clang -I"$G/gold15.KMz0REmT/src" -I"$G/userland/src" -target arm64-apple-ios16.5 -isysroot "$G/xnu-deps/sdk/iPhoneOS16.5.xnu.sdk" -fblocks -O1 -fuse-ld=lld -framework CoreFoundation -framework IOKit)
"${CL[@]}" -o root/bin/health41 "$W/health41.c"
"${CL[@]}" -dynamiclib -lobjc -install_name /redwood/lib/libredwood.dylib -o root/lib/libredwood.dylib live-inject.c
"${CL[@]}" -dynamiclib -lobjc -install_name /redwood/lib/libredwood-sb.dylib -o root/lib/libredwood-sb.dylib inject_sb.c
python3 "$W/test41.py" "$K"
python3 - <<'PY'
import plistlib
from pathlib import Path
p=Path('root/LaunchDaemons/com.redwood.health41.plist');p.open('xb').write(plistlib.dumps(dict(Label='com.redwood.health41',ProgramArguments=['/redwood/bin/health41'],RunAtLoad=True,StandardOutPath='/dev/console',StandardErrorPath='/dev/console',UserName='mobile',ProcessType='Background')))
PY
LD_LLD=$(command -v ld.lld) bash build.sh -DMENU_DEFAULT_XNU=1 -DXNU_ROOT_EMMC=0 -DXNU_ROOT_SD=1 -DXNU_CORES=7 -DXNU_WATCH_SECONDS=870 -DXNU_WDT_SECONDS=0 -DXNU_RETURN_AFTER='"810"' -DXNU_EXTRA_ARGS='"cpus=7 mali=00 gpu=0 metal=0 gl=1 caenv=OSMESA_SOFTWARE=1 goldvar=0 var_store=0 fbscale=2 fbtrace=1 fbshot=0 fb_hz=90 gold_hz=90 fb_threads=5 fb_queue=3 fb_beat=1 gold_vib=2 gold_keys=1 gold_rtc=1 gold_slots=1 gold_dirty=0 gold_board=6833 gold_wrap=0x10026000 gold_kpd=0x10010000 gold_diag=1 gold_spm=0x10006000 gold_dsi=0x14013000 sb_wallpaper=1 touchscreen=5 gold_hold=1 gold_wake=1 fb_flip=0"' 2>compile.log
python3 "$G/tools/apfs/mkapfs.py" -z --plain fw -o root.apfs redwood=root
for f in bin/gl_test bin/health41 lib/libOSMesa.8.dylib lib/libredwood.dylib lib/libredwood-sb.dylib lib/libredwood-gl.dylib sbin/init etc/var.skel share/wallpaper.jpg LaunchDaemons/com.redwood.health41.plist;do python3 "$G/tools/apfs/apfs.py" cat root.apfs "/$f" | cmp - "root/$f";done
python3 "$G/bootchain/pack_xaga.py" --base "$BASE" --android "$BASE" --loader "$D/mtkloader.bin" --kernel "$K/kernel" --ramdisk "$D/root.apfs" --flashboot "$T/flashboot.apfs" --out "$D/GOLD41.img" --manifest "$D/GOLD41.json" >pack.log
python3 "$W/../scripts/verify-chain.py" GOLD41.img
python3 - "$W/../scripts/verify-gold14.py" "$T/GOLD40.img" "$K" "$G/tools/apfs" <<'PY'
from pathlib import Path
import sys
s=Path(sys.argv[1]).read_text();exec(s[:s.index('old,android,ref=')]);l,a,e=parse(Path(sys.argv[2]));n,b,f=parse(Path('GOLD41.img'));assert a==b and e['flashboot']==f['flashboot'] and f['kernel']==(Path(sys.argv[3])/'kernel').read_bytes() and f['ramdisk']==Path('root.apfs').read_bytes()
for x in [b'GOLD41-SDROOT',b'gold_vib=2',b'gold_dirty=0',b'gold_diag=1',b'goldvar=0 var_store=0',b'sd_root=1',b'loader_return_after=810',b'gold_hz=90',b'GOLD19b watcher 870s']:assert x in n,x
assert b'gold_local=' not in n and b'gold_ci=' not in n
for x in [b'G41 VIBR id=',b'G41 power t=',b'G41 codec ok=',b'G41 sd reads=',b'G41 DSI',b'G38 RTC epoch=',b'G36 sd0 p2 verified',b'G32 AS cfg=']:assert x in f['kernel'],x
sys.path.insert(0,sys.argv[4]);import apfs
Path('old.apfs').write_bytes(e['ramdisk'])
def inventory(name):
 c=apfs.Container(name);v=apfs.pick_volume(c,None);table={}
 for path,_,fid,t in apfs.walk(v,apfs.ROOT_DIR_INO_NUM):
  obj=v.inode(fid);table[path]=(obj.mode,obj.owner,obj.group,hashlib.sha256(obj.contents() if t!=4 else b'').digest())
 assert c.blocks.cksum_bad==0;c.close();return table
old=inventory('old.apfs');new=inventory('root.apfs');changed={k for k in set(old)|set(new) if old.get(k)!=new.get(k)};assert changed=={'/bin/health41','/LaunchDaemons/com.redwood.health41.plist','/lib/libredwood.dylib','/lib/libredwood-sb.dylib'},changed
assert b'G41 FAULT bb' in Path('root/lib/libredwood.dylib').read_bytes() and b'G41 FAULT sb' in Path('root/lib/libredwood-sb.dylib').read_bytes();m=json.loads(Path('GOLD41.json').read_text());assert not m['device_written'] and m['output_sha256']==hashlib.sha256(Path('GOLD41.img').read_bytes()).hexdigest();print('PASS',m['output_sha256'],m['output_bytes'])
PY
cp GOLD41.json "$W/"
cp --update=none GOLD41.img /mnt/c/Users/builder/Desktop/hakios-gold-GOLD41-SDROOT.img
cmp GOLD41.img /mnt/c/Users/builder/Desktop/hakios-gold-GOLD41-SDROOT.img
