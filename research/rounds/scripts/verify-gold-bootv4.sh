#!/bin/bash
# Verify the packed boot v4 image without trusting the packer's own report:
# re-read the header, find the LK kernel at its declared offset, confirm the
# ramdisk, and check the vendor DTB bytes came from our vendor_boot unchanged.
set -uo pipefail
R=/home/builder/hakios/YukinoXNU
cd "$R" || exit 1
IMG=out/xiaomi-gold-lk-boot-v4.img
REP=out/xiaomi-gold-lk-boot-v4.json

echo "=== files ==="
ls -la "$IMG" "$REP" 2>/dev/null
sha256sum "$IMG"

echo
echo "=== packer report ==="
cat "$REP" 2>/dev/null | head -40

echo
echo "=== independent structure check ==="
python3 - "$IMG" inputs/xiaomi-gold/vendor_boot_a.img out/xiaomi-gold/llvm-debug/lk.bin <<'PY'
import hashlib, struct, sys

img = open(sys.argv[1], 'rb').read()
vendor = open(sys.argv[2], 'rb').read()
lk = open(sys.argv[3], 'rb').read()

magic = img[:8]
ver = struct.unpack_from('<I', img, 40)[0]
hsize = struct.unpack_from('<I', img, 20)[0]
ksize, rsize = struct.unpack_from('<II', img, 8)
sig = struct.unpack_from('<I', img, 1580)[0]
page = 4096

print(f"magic={magic} header_version={ver} header_size={hsize}")
print(f"kernel_size={ksize} ramdisk_size={rsize} signature_size={sig}")
print(f"cmdline={img[44:44+512].split(b'\0')[0][:50]}")
print(f"os_version={struct.unpack_from('<I', img, 16)[0]:#x}")

k_off = page
kernel = img[k_off:k_off + ksize]
print()
print(f"kernel at {k_off}: {len(kernel)} bytes")
print(f"  arm64 magic at +56: {kernel[56:60]}")
print(f"  image_size field:   {struct.unpack_from('<Q', kernel, 16)[0]} (len={len(kernel)})")

# Is it our LK? The packer may compress; compare directly then by decompression.
same = hashlib.sha256(kernel).hexdigest() == hashlib.sha256(lk).hexdigest()
print(f"  identical to lk.bin: {same}")
if not same:
    import gzip
    try:
        d = gzip.decompress(kernel)
        print(f"  gzip-decompressed:  {len(d)} bytes, matches lk.bin: {d == lk}")
    except Exception as e:
        print(f"  not gzip ({e}); trying lz4 legacy")
        try:
            import lz4.legacy as ll
            d = ll.decompress(kernel)
            print(f"  lz4-decompressed:   {len(d)} bytes, matches lk.bin: {d == lk}")
        except Exception as e2:
            print(f"  lz4 failed too: {e2}")

r_off = page + ((ksize + page - 1) // page) * page
ramdisk = img[r_off:r_off + rsize]
print()
print(f"ramdisk at {r_off}: {len(ramdisk)} bytes, magic={ramdisk[:2]}")
if ramdisk[:2] == b'\x1f\x8b':
    import gzip, io
    try:
        cpio = gzip.decompress(ramdisk)
        print(f"  gzip -> {len(cpio)} bytes cpio, starts {cpio[:6]}")
    except Exception as e:
        print(f"  gzip decode failed: {e}")

print()
print("=== vendor dtb provenance ===")
vsize = struct.unpack_from('<I', vendor, 2100)[0]
print(f"vendor_boot dtb_size={vsize}")
# the packer keeps the table; look for the same dtb bytes inside the image
needle = vendor[4096:4096+min(vsize, 64)]
pos = img.find(needle)
print(f"first 64 bytes of vendor dtb found in image at: {pos if pos >= 0 else 'NOT FOUND'}")
print()
print(f"total image {len(img)} bytes, sha256 {hashlib.sha256(img).hexdigest()}")
PY
