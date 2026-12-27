#!/bin/bash
# Final verification of the gold boot v4 image, decompressing what it contains.
set -uo pipefail
R=/home/builder/hakios/YukinoXNU
cd "$R" || exit 1

python3 - out/xiaomi-gold-lk-boot-v4.img out/xiaomi-gold-lk-boot-v4.json \
          out/xiaomi-gold/llvm-debug/lk.bin \
          inputs/xiaomi-gold/vendor_boot_a.img \
          inputs/xiaomi-gold/boot_a.base.img <<'PY'
import gzip, hashlib, json, struct, sys

img = open(sys.argv[1], 'rb').read()
rep = json.load(open(sys.argv[2]))
lk  = open(sys.argv[3], 'rb').read()
vendor = open(sys.argv[4], 'rb').read()
stock = open(sys.argv[5], 'rb').read()
page = 4096

print("=== header ===")
ver, = struct.unpack_from('<I', img, 40)
hsz, = struct.unpack_from('<I', img, 20)
ksize, rsize = struct.unpack_from('<II', img, 8)
sig, = struct.unpack_from('<I', img, 1580)
cmd = img[44:44+512].split(b'\0')[0]
print(f"  magic={img[:8]} version={ver} header_size={hsz}")
print(f"  kernel_size={ksize} ramdisk_size={rsize} signature_size={sig}")
print(f"  cmdline={cmd[:60]}")
print(f"  os_version={struct.unpack_from('<I', img, 16)[0]:#x} (stock {struct.unpack_from('<I', stock, 16)[0]:#x})")

print("\n=== kernel ===")
k = img[page:page+ksize]
print(f"  {len(k)} bytes, magic={k[:2].hex()}")
d = gzip.decompress(k)
print(f"  gunzip -> {len(d)} bytes")
print(f"  identical to lk.bin: {d == lk}")
print(f"  arm64 magic at +56: {d[56:60]}")
print(f"  image_size field: {struct.unpack_from('<Q', d, 16)[0]} (len={len(d)})")

print("\n=== ramdisk ===")
r_off = page + ((ksize + page - 1)//page)*page
r = img[r_off:r_off+rsize]
print(f"  {len(r)} bytes at {r_off}, magic={r[:2].hex()}")
cpio = gzip.decompress(r)
print(f"  gunzip -> {len(cpio)} bytes, starts {cpio[:6]}")

print("\n=== vendor dt table kept unchanged ===")
lay = rep["vendor_layout"]
off, size = lay["dtb_offset"], lay["dtb_size"]
region_img = img[page + ((ksize+page-1)//page)*page + ((rsize+page-1)//page)*page:]
region_vnd = vendor[off:off+size]
entry_off, entry_size = 64, lay["dtb"]["entries"][0]["size"]
blob_vnd = region_vnd[entry_off:entry_off+entry_size]
blob_hash = hashlib.sha256(blob_vnd).hexdigest()
print(f"  vendor dt-table region {size} bytes = 64 header + {entry_size} blob")
print(f"  blob sha256 = {blob_hash}")
print(f"  report says = {lay['dtb']['entries'][0]['sha256']}")
print(f"  match       = {blob_hash == lay['dtb']['entries'][0]['sha256']}")
print(f"  compatible  = {lay['dtb']['entries'][0]['compatible']}")
found = img.find(blob_vnd[:64])
print(f"  the same blob appears in our image at: {found if found >= 0 else 'NOT FOUND'}")

print("\n=== sizes ===")
print(f"  image {len(img)} bytes (partition 67108864) -> {'full size' if len(img)==67108864 else 'SHORT'}")
print(f"  sha256 {hashlib.sha256(img).hexdigest()}")
PY
