#!/bin/bash
# Verify the milestone-D kernel build actually landed, and summarize what it proves.
set -uo pipefail
R=/home/builder/hakios/YukinoXNU
cd "$R" || exit 1

echo "=== 日志尾部 ==="
tail -15 /home/builder/hakios/logs/xnu-linux-2.log

echo
echo "=== 产物清单 ==="
OUT=out/xiaomi-gold/xnu/linux
ls -la "$OUT"/kernel "$OUT"/payload.bin "$OUT"/build.json "$OUT"/payload.json 2>/dev/null | sed 's/^/  /'

echo
echo "=== kernel 文件类型/大小 ==="
file "$OUT/kernel" 2>/dev/null | sed 's/^/  /'
du -h "$OUT/kernel" 2>/dev/null | sed 's/^/  /'

echo
echo "=== build.json 关键字段 ==="
python3 - "$OUT/build.json" <<'PY'
import json, sys
d = json.load(open(sys.argv[1]))
for k in ("success","compiler","undefined_symbols","hardware_boot_verified","ios_boot_verified"):
    print(f"  {k}: {d.get(k)}")
print("  artifacts:")
for name, info in d.get("artifacts", {}).items():
    print(f"    {name}: {info.get('size')} bytes  sha256={info.get('sha256','')[:16]}...")
PY
