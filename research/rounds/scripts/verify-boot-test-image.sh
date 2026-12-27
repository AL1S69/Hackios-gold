#!/bin/bash
# Verify the boot-test image, preserve it as a candidate, and state exactly what it
# contains. Then the test instructions are written from these facts.
set -uo pipefail
R=/home/builder/hakios/YukinoXNU
cd "$R" || exit 1
IMG=out/xiaomi-gold-lk-boot-v4.img
LK=out/xiaomi-gold/llvm-ramoops-display-xnu-bootstrap-xnu-bundle-debug/lk.bin
W=out/xiaomi-gold/userland
DEST=out/xiaomi-gold/candidates/1b191cb/boot-test-1

echo "=== image ==="
ls -la "$IMG" | sed 's/^/  /'
sha256sum "$IMG" | sed 's/^/  /'
sha256sum "$LK" | sed 's/^/  /'
ls -la "$LK" | sed 's/^/  /'

echo
echo "=== the auto-confirm code really is in the image ==="
if grep -qa 'auto-confirming the default' "$LK"; then
    echo "  FOUND: 'YukinoXNU: auto-confirming the default (XNU) entry'"
else
    echo "  MISSING auto-confirm string"
fi
if grep -qa 'YukinoXNU boot menu' "$LK"; then echo "  menu strings present"; fi

echo
echo "=== payload embedded + integrity ==="
python3 - "$IMG" "$LK" "$W/xnu-userland-payload.bin" <<'PY'
import sys, struct, zlib
img, lkbin, pay = sys.argv[1], sys.argv[2], sys.argv[3]
d = open(img, 'rb').read()
ks = struct.unpack_from('<I', d[:4096], 8)[0]
page = struct.unpack_from('<I', d[:4096], 36)[0] or 4096
raw = zlib.decompressobj(16+zlib.MAX_WBITS).decompress(d[page:page+ks])
lk = open(lkbin, 'rb').read()
p = open(pay, 'rb').read()
diff = [i for i in range(min(len(raw), len(lk))) if raw[i] != lk[i]]
print(f"  kernel slot compressed : {ks} bytes ({ks/1048576:.2f} MiB, loader cap ~15 MiB)")
print(f"  decompressed size      : {len(raw)} (lk.bin {len(lk)})")
print(f"  differing bytes        : {len(diff)}  all inside text_offset: {all(8 <= i < 16 for i in diff) if diff else True}")
print(f"  payload embedded at    : {lk.find(p):#x}" if lk.find(p) >= 0 else "  payload NOT embedded")
PY

echo
echo "=== preserve candidate ==="
mkdir -p "$DEST"
cp -f "$IMG" "$DEST/gold-lk-boot-v4-boot-test.img"
cp -f out/xiaomi-gold-lk-boot-v4.json "$DEST/boot-v4.json" 2>/dev/null || true
cp -f "$W/xnu-userland-payload.bin" "$DEST/xnu-payload.bin"
cp -f "$W/xnu-userland-payload.json" "$DEST/xnu-payload.json"
cp -f out/xiaomi-gold/xnu/linux/kernel "$DEST/kernel"
cp -f out/xiaomi-gold/xnu/linux/build.json "$DEST/kernel-build.json" 2>/dev/null || true
(cd "$DEST" && sha256sum kernel xnu-payload.bin gold-lk-boot-v4-boot-test.img > sha256.txt)
cat "$DEST/sha256.txt" | sed 's/^/  /'

echo
echo "=== the rooted image to restore afterwards ==="
for f in inputs/xiaomi-gold/boot_a.base.img /work/gold/_ref/device/boot_a_rooted_alpha.img; do
    if [ -f "$f" ]; then echo "  present: $f"; sha256sum "$f" | sed 's/^/    /'; fi
done
