#!/bin/bash
set -euo pipefail
G=/home/builder/hakios/gold-hakios
IMG=$G/out-gold-GOLDSD06-memory-root.img
K=$G/out-kernels/mach.golssd06.bcm2837
python3 /work/gold/scripts/inspect-boot-image.py "$IMG" > /tmp/golssd06-memory-inspect.txt
cat /tmp/golssd06-memory-inspect.txt | grep -E 'XNUP offset|debug=0x8 serial=3 rd=md0|RAMDisk|SD|sd_root|mali='
grep -q 'debug=0x8 serial=3 rd=md0 cpus=8 mali=0 touchscreen=4 loader_return_after=0' /tmp/golssd06-memory-inspect.txt
python3 - <<'PY' "$IMG"
import gzip,struct,sys
b=open(sys.argv[1],'rb').read();pg=struct.unpack_from('<I',b,36)[0] or 4096;ks=struct.unpack_from('<I',b,8)[0];r=gzip.decompress(b[pg:pg+ks]);p=r.find(b'XNUP');magic,size=struct.unpack_from('<II',r,p);assert magic==0x50554e58
q=p+8;end=q+size;es={}
while q+24<=end:
 n=r[q:q+16].split(b'\0')[0]
 if not n:break
 z=struct.unpack_from('<I',r,q+16)[0];es[n.decode()]=r[q+24:q+24+z];q+=24+((z+15)&~15)
print('XNUP entries', {k:len(v) for k,v in es.items()})
assert set(es)=={'kernel','ramdisk','flashboot'}
assert len(es['ramdisk'])==4*1024*1024
PY
sha256sum "$IMG" "$K"
