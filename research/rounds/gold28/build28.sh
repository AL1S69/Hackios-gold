#!/bin/bash
set -euo pipefail
G=/home/builder/hakios/gold-hakios;W=$(cd "$(dirname "$0")" && pwd);T=$G/gold27final.8kj7xPkL;K=$G/gold27sd.nZy1RA4V
BASE=/home/builder/hakios/YukinoXNU/inputs/xiaomi-gold/boot_a.base.img
D=$(mktemp -d "$G/gold28.XXXXXXXX");echo "$D";cd "$D"
echo "9e1efb459d8c10a8b6c943a61ba4b3ade12509c0ba75519c5c77cebf65ad23f9  $T/GOLD27.img" | sha256sum -c -
echo "63e1a3cd53610f5c2bb2b6a4232e931f3bd5b66dd770bda6495bf42e2dccf577  $BASE" | sha256sum -c -
cp "$T"/*.h "$T"/start.S "$T"/link.ld "$T"/build.sh "$T"/mtkloader.c "$T"/gl_test.c "$T"/var_store.c "$W/vertex28.h" .
cp -a "$T/root" root
python3 - "$W" <<'PY'
from pathlib import Path
import difflib,sys
W=Path(sys.argv[1]);
for n in ['var_store.c','gl_test.c','mtkloader.c']:
 p=Path(n);old=s=p.read_text();assert s==(W/n).read_text()
 if n=='var_store.c':
  s=s.replace('(void)envp;','environ=envp;').replace('if (!boot_arg_is("goldvar","1"))return 0;', '''if (!boot_arg_is("goldvar","1"))return 0;
    gv_note(!strcmp(what,"load")?"G28 VAR argv=load":!strcmp(what,"watch")?"G28 VAR argv=watch":"G28 VAR unexpected argv");''')
  s=s.replace('printf("var_store: %s cannot be written', 'gv_note("G28 VAR watch open failed");printf("var_store: %s cannot be written').replace('printf("var_store: %s: %s (SD archive unavailable)', 'gv_note("G28 VAR load open failed");printf("var_store: %s: %s (SD archive unavailable)')
  s=s.replace('if(marker>=0){close(marker);','if(marker<0)gv_note("G28 VAR marker error");if(marker>=0){close(marker);')
  s=s.replace('if(!short_files && h.slot==','if(!short_files && h.slot==')
 elif n=='gl_test.c':
  s=s.replace('#include "compute.h"','#include "compute.h"\n#include "vertex28.h"').replace('compute27();','compute27();\n        if(!pass && width==128 && height==128)probe28();')
 else:s=s.replace('GOLD27','GOLD28')
 assert old!=s;p.write_text(s);(W/(n+'.patch')).write_text(''.join(difflib.unified_diff(old.splitlines(True),s.splitlines(True))))
PY
export PATH="$G/xnu-deps/host/bin:$PATH"
xnu-clang -arch arm64 -Os -static -nostdlib -ffreestanding -fno-stack-protector -fno-builtin -Wall -Wextra -I"$G/userland/libmini" -Wl,-e,_main -Wl,-pagezero_size,0x100000000 -o root/bin/var_store var_store.c "$G/userland/obj/mini.o" "$G/userland/obj/start.o"
clang -target arm64-apple-ios16.5 -isysroot "$G/xnu-deps/sdk/iPhoneOS16.5.xnu.sdk" -fblocks -O1 -fuse-ld=lld -framework CoreFoundation -framework IOKit root/lib/libOSMesa.8.dylib -o root/bin/gl_test gl_test.c
python3 "$W/../gold27/testslots.py" "$D/var_store.c"
python3 - <<'PY'
import struct,subprocess as sp
from pathlib import Path
p=Path('root/bin/var_store');b=p.read_bytes();o=32;entry=None
for _ in range(struct.unpack_from('<I',b,16)[0]):
 c,z=struct.unpack_from('<II',b,o)
 if c==0x80000028:entry=struct.unpack_from('<Q',b,o+8)[0]
 o+=z
syms={l.split()[-1]:int(l.split()[0],16) for l in sp.check_output(['llvm-nm',str(p)],text=True).splitlines() if len(l.split())==3 and l.split()[-1] in ['_main','_start']};print(syms,entry);assert entry+0x100000000==syms['_main']!=syms['_start']
PY
LD_LLD=$(command -v ld.lld) bash build.sh -DMENU_DEFAULT_XNU=1 -DXNU_ROOT_EMMC=0 -DXNU_ROOT_SD=0 -DXNU_CORES=7 -DXNU_WATCH_SECONDS=870 -DXNU_WDT_SECONDS=0 -DXNU_RETURN_AFTER='"600"' -DXNU_EXTRA_ARGS='"cpus=7 mali=00 gpu=0 metal=0 gl=1 caenv=OSMESA_SOFTWARE=1 goldvar=0 var_store=1 var_save_ms=20000 fbscale=2 fbtrace=8 fbshot=5 fbshot_w=36 fbshot_every=60 touchscreen=5 gold_hold=1 gold_wake=1 fb_flip=0"' 2>compile.log
python3 "$G/tools/apfs/mkapfs.py" -z --plain fw -o root.apfs redwood=root
for f in bin/var_store LaunchDaemons/com.redwood.varstore.plist bin/gl_test lib/libOSMesa.8.dylib lib/libredwood.dylib sbin/init etc/rc.jobs;do python3 "$G/tools/apfs/apfs.py" cat root.apfs "/$f" | cmp - "root/$f";done
python3 "$G/bootchain/pack_xaga.py" --base "$BASE" --android "$BASE" --loader "$D/mtkloader.bin" --kernel "$K/kernel" --ramdisk "$D/root.apfs" --flashboot "$G/userland/boot.apfs" --out "$D/GOLD28.img" --manifest "$D/GOLD28.json" >pack.log
python3 "$W/../scripts/verify-chain.py" GOLD28.img
python3 - "$W/../scripts/verify-gold14.py" "$T/GOLD27.img" <<'PY'
from pathlib import Path
import sys
s=Path(sys.argv[1]).read_text();exec(s[:s.index('old,android,ref=')]);l,a,e=parse(Path(sys.argv[2]));n,b,f=parse(Path('GOLD28.img'));assert a==b and e['flashboot']==f['flashboot'] and e['kernel']==f['kernel'] and f['ramdisk']==Path('root.apfs').read_bytes()
for m in (b'GOLD28-SDF',b'G23 handoff',b'SDF selected=',b'GOLD19b watcher 870s',b'touchscreen=5',b'goldvar=0 var_store=1',b'G27 SD layout valid'):assert m in n,m
assert b'G28 VAR argv=load' in Path('root/bin/var_store').read_bytes() and b'G28 feedback=' in Path('root/bin/gl_test').read_bytes()
m=json.loads(Path('GOLD28.json').read_text());assert not m['device_written'] and m['output_sha256']==hashlib.sha256(Path('GOLD28.img').read_bytes()).hexdigest();print('PASS',m['output_sha256'],m['output_bytes'])
PY
cp GOLD28.json "$W/"
cp --update=none GOLD28.img /mnt/c/Users/builder/Desktop/hakios-gold-GOLD28-G57-SDVAR.img
cmp GOLD28.img /mnt/c/Users/builder/Desktop/hakios-gold-GOLD28-G57-SDVAR.img
