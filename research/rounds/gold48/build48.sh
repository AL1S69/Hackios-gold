#!/bin/bash
set -eu -o pipefail
G=/home/builder/hakios/gold-hakios;W=$(cd "$(dirname "$0")" && pwd);T=$G/gold47pack.t0YLnDSF
D=$(mktemp -d "$G/gold48pack.XXXXXXXX");echo "$D";cd "$D"
echo "f0e5c691e3f77158810b2788e3570d18e9cc827ceaf7272dba83ade9f6dfc312  $T/GOLD47.img" | sha256sum -c -
cp "$T"/*.h "$T"/{start.S,link.ld,build.sh,mtkloader.c} "$W"/{art.h,logic.h,menu.h,ui.h,test.c} .
cmp mtkloader.c "$W/vendor/mtkloader.c";cmp gold17_power.h "$W/vendor/gold17_power.h"
gcc -fsanitize=undefined -fno-sanitize-recover=all -O2 test.c -o test; ./test > "$W/menu.raw"
python3 - "$W" <<'PY'
from pathlib import Path
import sys,difflib,subprocess
w=Path(sys.argv[1]);p=Path('mtkloader.c');old=s=p.read_text();s=s[:s.index('static int xnu_requested(void)')]+'#include "menu.h"\n\n'+s[s.index('#if GPU_PROBE',s.index('static int boot_choice(void)')):];s=s.replace('GOLD47','GOLD48').replace('X6826B (MT6768)','Redmi Note 13 5G (MT6833)');p.write_text(s);(w/'loader.patch').write_text(''.join(difflib.unified_diff(old.splitlines(True),s.splitlines(True))))
p=Path('gold17_power.h');s=p.read_text();assert s.count('switch(reg) {')==1;p.write_text(s.replace('switch(reg) {','switch(reg) {\n    case 0x2a: case 0x592: case 0x594: case 0x596: case 0x108e: break;'))
with Path('link.ld').open('a') as f:f.write('\nASSERT(__loader_end <= 0x400c0000, "loader overlaps Android")\n')
line=next(l for l in (w.parent/'gold47/build.sh').read_text().splitlines() if l.startswith('LD_LLD='));subprocess.run(['bash','-ec',line.replace('MENU_DEFAULT_XNU=1','MENU_DEFAULT_XNU=0')],check=True)
PY
python3 - "$W" "$T" <<'PY'
from pathlib import Path
import sys,hashlib,json
w,t=map(Path,sys.argv[1:]);sys.path.insert(0,str(w.parent/'gold37'));import pack_xaga
s=(w.parent/'scripts/verify-gold14.py').read_text();exec(s[:s.index('old,android,ref=')]);l,a,e=parse(t/'GOLD47.img');base=Path('/home/builder/hakios/YukinoXNU/inputs/xiaomi-gold/boot_a.base.img').read_bytes();assert hashlib.sha256(base).hexdigest()=='63e1a3cd53610f5c2bb2b6a4232e931f3bd5b66dd770bda6495bf42e2dccf577';loader=Path('mtkloader.bin').read_bytes();image,m=pack_xaga.build_image(base,base,loader,e['kernel'],e['ramdisk'],e['flashboot']);p=Path('GOLD48.img');p.write_bytes(image);n,b,f=parse(p);assert a==b and e==f and len(image)<64*1024**2
assert b'GOLD48-SDROOT' in n and b'G24 triangle closed gate=' in f['kernel'] and b'GOLDSD06 session' not in f['kernel']
def args(x):return x.split(b'debug=0x8 serial=3 rd=md0 ',1)[1].split(bytes(1),1)[0]
assert args(n)==args(l);m.update(device_written=False,loader_bytes=len(loader),output_bytes=len(image),output_sha256=hashlib.sha256(image).hexdigest(),payload_equal_to='GOLD47');Path('GOLD48.json').write_text(json.dumps(m,indent=2));print(m)
PY
python3 "$W/../scripts/verify-chain.py" GOLD48.img
cp GOLD48.json "$W/";cp --update=none GOLD48.img /mnt/c/Users/builder/Desktop/hakios-gold-GOLD48-MENU.img;cmp GOLD48.img /mnt/c/Users/builder/Desktop/hakios-gold-GOLD48-MENU.img
