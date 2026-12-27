#!/bin/bash
set -euo pipefail
G=/home/builder/hakios/gold-hakios;W=$(cd "$(dirname "$0")" && pwd);T=$G/gold47pack.t0YLnDSF;L=$G/gold48pack.gERgjDrr
D=$(mktemp -d "$G/gold49pack.XXXXXXXX");echo "$D";cd "$D"
echo "fb880fdb399b7e3d09752904d68ef6dfd72f958e383bd891f751d99fb22c2e6c  $L/GOLD48.img" | sha256sum -c -
cp -a "$T/root" root;cp "$T/inject_sb.c" .;cp "$L/mtkloader.bin" .
python3 - "$W" <<'PY'
from pathlib import Path
import sys,difflib
w=Path(sys.argv[1]);p=Path('inject_sb.c');old=p.read_text();a=old.index('static void\nput_wallpaper(int attempt)');b=old.index('/*\n * The switcher of running',a);s=old[:a]+(w/'wall.inc').read_text()+'\n'+old[b:];p.write_text(s);(w/'sb.patch').write_text(''.join(difflib.unified_diff(old.splitlines(True),s.splitlines(True))))
p=Path('mtkloader.bin');b=p.read_bytes();assert b'GOLD48-SDROOT' in b;p.write_bytes(b.replace(b'GOLD48',b'GOLD49'))
PY
CL=(clang -I"$G/gold15.KMz0REmT/src" -I"$G/userland/src" -target arm64-apple-ios16.5 -isysroot "$G/xnu-deps/sdk/iPhoneOS16.5.xnu.sdk" -fblocks -O1 -fuse-ld=lld -framework CoreFoundation -lobjc -dynamiclib)
"${CL[@]}" -framework IOKit -install_name /redwood/lib/libredwood-sb.dylib -o root/lib/libredwood-sb.dylib inject_sb.c 2>sb.log || { cp sb.log "$W/";exit 1; }
"${CL[@]}" -framework Foundation -install_name /redwood/lib/libredwood-tweaks.dylib -o root/lib/libredwood-tweaks.dylib "$W/inject_tweaks.c" "$W/ax.m"
python3 "$G/tools/apfs/mkapfs.py" -z --plain fw -o root.apfs redwood=root
python3 - "$W" "$L" "$G/tools/apfs" <<'PY'
from pathlib import Path
import sys,json,hashlib
w,t,ap=map(Path,sys.argv[1:]);sys.path[:0]=[str(ap),str(w.parent/'gold37')];import apfs,pack_xaga
s=(w.parent/'scripts/verify-gold14.py').read_text();exec(s[:s.index('old,android,ref=')]);l,a,e=parse(t/'GOLD48.img');base=Path('/home/builder/hakios/YukinoXNU/inputs/xiaomi-gold/boot_a.base.img').read_bytes();assert hashlib.sha256(base).hexdigest()=='63e1a3cd53610f5c2bb2b6a4232e931f3bd5b66dd770bda6495bf42e2dccf577';image,m=pack_xaga.build_image(base,base,Path('mtkloader.bin').read_bytes(),e['kernel'],Path('root.apfs').read_bytes(),e['flashboot']);p=Path('GOLD49.img');p.write_bytes(image);n,b,f=parse(p);assert n==l.replace(b'GOLD48',b'GOLD49') and a==b and all(e[k]==f[k] for k in ['kernel','flashboot']);Path('old.apfs').write_bytes(e['ramdisk']);assert f['ramdisk']==Path('root.apfs').read_bytes()
def inv(name):
 c=apfs.Container(name);v=apfs.pick_volume(c,None);table={}
 for path,_,fid,t in apfs.walk(v,apfs.ROOT_DIR_INO_NUM):
  obj=v.inode(fid);table[path]=(obj.mode,obj.owner,obj.group,hashlib.sha256(obj.contents() if t!=4 else b'').digest())
 assert c.blocks.cksum_bad==0;c.close();return table
old,new=inv('old.apfs'),inv('root.apfs');changed={k for k in set(old)|set(new) if old.get(k)!=new.get(k)};assert changed=={'/lib/libredwood-sb.dylib','/lib/libredwood-tweaks.dylib'},changed
for file,marker in [('sb',b'G49 wallpaper'),('tweaks',b'G49 AX native panel')]:
 path='/lib/libredwood-'+file+'.dylib';data=Path('root'+path).read_bytes();assert marker in data and new[path][3]==hashlib.sha256(data).digest()
m.update(device_written=False,output_bytes=len(image),output_sha256=hashlib.sha256(image).hexdigest(),changed=sorted(changed));Path('GOLD49.json').write_text(json.dumps(m,indent=2));print(m)
PY
python3 "$W/../scripts/verify-chain.py" GOLD49.img
cp GOLD49.json "$W/";cp --update=none GOLD49.img /mnt/c/Users/builder/Desktop/hakios-gold-GOLD49-MENU.img;cmp GOLD49.img /mnt/c/Users/builder/Desktop/hakios-gold-GOLD49-MENU.img
