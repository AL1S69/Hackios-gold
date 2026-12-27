#!/bin/bash
# Did the kernel finally link and publish? Check the artifacts and any remaining
# undefined symbols.
set -uo pipefail
R=/home/builder/hakios/YukinoXNU
cd "$R" || exit 1
OUT=out/xiaomi-gold/xnu/linux

echo "=== 产物 ==="
ls -la "$OUT"/kernel "$OUT"/payload.bin "$OUT"/build.json 2>/dev/null | sed 's/^/  /'

echo
echo "=== kernel 类型/大小 ==="
file "$OUT/kernel" 2>/dev/null | sed 's/^/  /'
du -h "$OUT/kernel" 2>/dev/null | sed 's/^/  /'

echo
echo "=== build.json 关键字段 ==="
python3 - "$OUT/build.json" <<'PY'
import json,sys
d=json.load(open(sys.argv[1]))
print("  success:", d.get("success"))
print("  undefined_symbols:", d.get("undefined_symbols"))
print("  hardware_boot_verified:", d.get("hardware_boot_verified"))
print("  ios_boot_verified:", d.get("ios_boot_verified"))
for n,i in d.get("artifacts",{}).items():
    print(f"  artifact {n}: {i.get('size')} B")
PY

echo
echo "=== 若仍有错，找未定义符号 ==="
tail -20 /home/builder/hakios/logs/xnu-linux-4.log | grep -iE 'error|undefined|No rule|failed' | sed 's/^/  /'
