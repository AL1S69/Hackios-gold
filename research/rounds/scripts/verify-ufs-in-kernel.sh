#!/bin/bash
# Confirm the UFS driver is actually linked into the kernel, and fix the candidate
# sha256 listing (the previous one accidentally hashed sha256.txt itself).
set -uo pipefail
R=/home/builder/hakios/YukinoXNU
cd "$R" || exit 1
TOOLS=build/tools/xnu-linux/bin
DEST="out/xiaomi-gold/candidates/1b191cb/xnu-userland-ufs"

echo "=== UFS driver symbols in the kernel ==="
"$TOOLS/arm64-apple-darwin22-nm" out/xiaomi-gold/xnu/linux/kernel 2>/dev/null \
    | grep -E '_mt6833_ufs_(prepare|power|legacy_mode)$' | sed 's/^/  /'
echo "  --- platform bridge symbols:"
"$TOOLS/arm64-apple-darwin22-nm" out/xiaomi-gold/xnu/linux/kernel 2>/dev/null \
    | grep -E '_lk_xnu_platform_ufs(_resource|_prepare|_power)?$' | sed 's/^/  /'

echo
echo "=== payload receipt ==="
python3 - "$DEST/xnu-payload.json" <<'PY'
import json, sys
d = json.load(open(sys.argv[1]))
print("  command_line   :", d["command_line"])
print("  kernel_sha256  :", d["kernel_sha256"])
print("  ramdisk_sha256 :", d["ramdisk_sha256"])
print("  container_bytes:", d["container_bytes"])
PY

echo
echo "=== rewrite the candidate hash list (files only, excluding itself) ==="
cd "$DEST"
sha256sum kernel xnu-payload.bin xnu-payload.json build.json boot-v4.json gold-lk-boot-v4-userland-ufs.img 2>/dev/null > sha256.txt
cat sha256.txt | sed 's/^/  /'
