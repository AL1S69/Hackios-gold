#!/bin/bash
# Did the read-only APFS module actually link into the kernel?
set -uo pipefail
R=/home/builder/hakios/YukinoXNU
T=$R/build/tools/xnu-linux/bin
K=$R/out/xiaomi-gold/xnu/linux/kernel

echo "=== kernel ==="
ls -la "$K" | sed 's/^/  /'
sha256sum "$K" | sed 's/^/  /'

echo
echo "=== build.json ==="
python3 - "$R/out/xiaomi-gold/xnu/linux/build.json" <<'PY'
import json, sys
d = json.load(open(sys.argv[1]))
print("  success:", d.get("success"))
print("  undefined_symbols:", d.get("undefined_symbols"))
PY

echo
echo "=== APFS symbols in the kernel (a sample) ==="
"$T/arm64-apple-darwin22-nm" "$K" 2>/dev/null | grep -E '_(apfs_vfsops|apfs_vnodeop_opv_desc|apfs_mountroot|apfs_nx_open|apfs_vol_open|apfs_readdir|apfs_inode_get)$' | sed 's/^/  /'

echo
echo "=== count of apfs symbols ==="
"$T/arm64-apple-darwin22-nm" "$K" 2>/dev/null | grep -c '_apfs' | sed 's/^/  /'

echo
echo "=== is the filesystem registered in vfsconf? ==="
"$T/arm64-apple-darwin22-nm" "$K" 2>/dev/null | grep -E '_(vfstbllist|vfs_opv_descs|vfsconf)$' | sed 's/^/  /'

echo
echo "=== strings check: 'apfs' name present ==="
grep -c 'apfs' "$K" 2>/dev/null | sed 's/^/  matches: /'
echo "=== does the kernel build report apfs sources compiled? ==="
grep -c 'apfs' "$R/out/xiaomi-gold/xnu/linux/logs/xnu-kernel.log" 2>/dev/null | sed 's/^/  log mentions: /'
grep -m6 'apfs.*\.o' "$R/out/xiaomi-gold/xnu/linux/logs/xnu-kernel.log" 2>/dev/null | sed 's/^/  /'
