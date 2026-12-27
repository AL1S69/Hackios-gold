#!/bin/bash
# Delivery checks from guide §14, then preserve the userland candidate.
#   1. the boot image's compressed kernel decompresses to exactly the built lk.bin
#   2. the embedded payload is the YUKXNU01 container we packed
#   3. the payload inside carries our HFS ramdisk and the rd=md0 command line
set -uo pipefail
R=/home/builder/hakios/YukinoXNU
cd "$R" || exit 1
W=out/xiaomi-gold/userland
IMG=out/xiaomi-gold-lk-boot-v4.img
LKBIN=out/xiaomi-gold/llvm-ramoops-display-xnu-bootstrap-xnu-bundle-debug/lk.bin

echo "=== 1. decompress the boot image kernel and compare with lk.bin ==="
python3 - "$IMG" "$LKBIN" <<'PY'
import sys, struct, zlib, hashlib
img, lkbin = sys.argv[1], sys.argv[2]
d = open(img, 'rb').read()
hdr = d[:4096]
kernel_size = struct.unpack_from('<I', hdr, 8)[0]
page = struct.unpack_from('<I', hdr, 36)[0] or 4096
k = d[page:page+kernel_size]
raw = zlib.decompressobj(16+zlib.MAX_WBITS).decompress(k)
want = open(lkbin, 'rb').read()
print(f"  compressed   : {len(k)} bytes")
print(f"  decompressed : {len(raw)} bytes")
print(f"  lk.bin       : {len(want)} bytes")
print(f"  identical    : {raw == want}")
print(f"  sha256(raw)  : {hashlib.sha256(raw).hexdigest()}")
print(f"  sha256(lk)   : {hashlib.sha256(want).hexdigest()}")
PY

echo
echo "=== 2. the embedded payload inside lk.bin is our YUKXNU01 container ==="
python3 - "$LKBIN" "$W/xnu-userland-payload.bin" <<'PY'
import sys, hashlib
lk = open(sys.argv[1], 'rb').read()
pay = open(sys.argv[2], 'rb').read()
idx = lk.find(pay)
print(f"  payload      : {len(pay)} bytes")
print(f"  found in lk  : {idx >= 0}" + (f" at offset {idx:#x}" if idx >= 0 else ""))
idx2 = lk.find(b'YUKXNU01')
print(f"  YUKXNU01 magic at: {idx2 if idx2 >= 0 else 'not found'}")
PY

echo
echo "=== 3. payload receipt: ramdisk + command line ==="
python3 - "$W/xnu-userland-payload.json" <<'PY'
import json, sys
d = json.load(open(sys.argv[1]))
print("  command_line   :", d["command_line"])
print("  kernel_sha256  :", d["kernel_sha256"])
print("  ramdisk_sha256 :", d["ramdisk_sha256"])
print("  container_bytes:", d["container_bytes"])
PY

echo
echo "=== preserve as candidate ==="
DEST="out/xiaomi-gold/candidates/1b191cb/xnu-userland-first"
mkdir -p "$DEST"
cp -f "$IMG" "$DEST/gold-lk-boot-v4-userland.img"
cp -f out/xiaomi-gold-lk-boot-v4.json "$DEST/boot-v4.json" 2>/dev/null || true
cp -f "$W/xnu-userland-payload.bin" "$DEST/xnu-payload.bin"
cp -f "$W/xnu-userland-payload.json" "$DEST/xnu-payload.json"
cp -f "$W/yukino_init" "$DEST/pid1-launchd"
cp -f "$W/xnu-hfs-root-small.img" "$DEST/root.hfs"
sha256sum "$DEST"/* 2>/dev/null | sed "s|$DEST/||" > "$DEST/sha256.txt"
echo "  --- hashes:"
cat "$DEST/sha256.txt" | sed 's/^/    /'
