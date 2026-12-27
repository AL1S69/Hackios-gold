#!/bin/bash
# Offline verification of the packed image: what is inside, and does the kernel match?
set -uo pipefail
IMG=/home/builder/hakios/gold-hakios/out-gold-goldkernel.img
K=/home/builder/hakios/gold-hakios/out-kernels/mach.gold.bcm2837

python3 - "$IMG" "$K" <<'PY'
import sys, struct, zlib, hashlib
img, kern = sys.argv[1], sys.argv[2]
d = open(img, 'rb').read()
k = open(kern, 'rb').read()

print(f"image: {len(d)} bytes")
print(f"magic: {d[:8]}")
print(f"header_version: {struct.unpack_from('<I', d, 40)[0]}")
print(f"kernel_size: {struct.unpack_from('<I', d, 8)[0]}")
print(f"ramdisk_size: {struct.unpack_from('<I', d, 12)[0]}")

page = struct.unpack_from('<I', d, 36)[0] or 4096
ks = struct.unpack_from('<I', d, 8)[0]
raw = zlib.decompressobj(16+zlib.MAX_WBITS).decompress(d[page:page+ks])
print(f"decompressed: {len(raw)} bytes")

i = raw.find(b'XNUP')
print(f"XNUP at: {i}")
if i >= 0:
    size = struct.unpack_from('<I', raw, i+4)[0]
    p, end = i+8, i+8+struct.unpack_from('<I', raw, i+4)[0]
    while p + 40 <= end:
        name = raw[p:p+32].split(b'\x00')[0].decode(errors='replace')
        if not name:
            break
        esz = struct.unpack_from('<I', raw, p+32)[0]
        data = raw[p+40:p+40+esz]
        sha = hashlib.sha256(data).hexdigest()[:16]
        print(f"  entry {name!r}: {esz} bytes sha={sha}…")
        if name == 'kernel':
            print(f"    matches gold kernel: {data == k}")
        p += 40 + ((esz + 15) & ~15)
PY
