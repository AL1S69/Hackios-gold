#!/bin/bash
# Direct verification: are the exact kernel and ramdisk bytes inside the packed payload?
set -uo pipefail
IMG=/home/builder/hakios/gold-hakios/out-gold-goldkernel.img
K=/home/builder/hakios/gold-hakios/out-kernels/mach.gold.bcm2837
R=/home/builder/hakios/gold-hakios/userland/boot.apfs
L=/home/builder/hakios/gold-hakios/mtkloader/mtkloader.bin

python3 - "$IMG" "$K" "$R" "$L" <<'PY'
import sys, struct, zlib
img, kern, ram, ld = sys.argv[1:5]
d = open(img,'rb').read()
k = open(kern,'rb').read(); r = open(ram,'rb').read(); l = open(ld,'rb').read()
page = struct.unpack_from('<I', d, 36)[0] or 4096
ks = struct.unpack_from('<I', d, 8)[0]
raw = zlib.decompressobj(16+zlib.MAX_WBITS).decompress(d[page:page+ks])
print(f"inner payload: {len(raw)} bytes")
print(f"  gold kernel present : {raw.find(k) >= 0}  (at {raw.find(k)})")
print(f"  boot.apfs present   : {raw.find(r) >= 0}  (at {raw.find(r)})")
print(f"  loader present      : {raw.find(l) >= 0}  (at {raw.find(l)})")
print(f"  'goldkeys' string   : {b'goldkeys: PWRAP TOPSTATUS' in raw}")
print(f"  'boot: Darwin' str  : {b'boot: Darwin' in raw}")
PY
