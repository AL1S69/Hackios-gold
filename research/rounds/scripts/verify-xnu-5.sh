#!/bin/bash
# Final verification that the kernel linked and all artefacts published.
set -uo pipefail
R=/home/builder/hakios/YukinoXNU
cd "$R" || exit 1
OUT=out/xiaomi-gold/xnu/linux

echo "=== 产物 ==="
ls -la "$OUT"/kernel "$OUT"/payload.bin "$OUT"/build.json "$OUT"/payload.json 2>/dev/null | sed 's/^/  /'

echo
echo "=== kernel ==="
file "$OUT/kernel" 2>/dev/null | sed 's/^/  /'
du -h "$OUT/kernel" 2>/dev/null | sed 's/^/  /'

echo
echo "=== build.json ==="
python3 - "$OUT/build.json" <<'PY'
import json,sys
d=json.load(open(sys.argv[1]))
print("  success:", d.get("success"))
print("  undefined_symbols:", d.get("undefined_symbols"))
print("  hardware_boot_verified:", d.get("hardware_boot_verified"))
print("  ios_boot_verified:", d.get("ios_boot_verified"))
for n,i in d.get("artifacts",{}).items():
    print(f"    {n}: {i.get('size')} B sha256={i.get('sha256','')[:16]}...")
PY
