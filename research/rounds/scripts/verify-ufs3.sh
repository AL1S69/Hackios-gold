#!/bin/bash
# Verify the finished kernel build (rc, log tail, kernel, build.json).
set -uo pipefail
R=/home/builder/hakios/YukinoXNU
L=/home/builder/hakios/logs/xnu-linux-ufs3.log
echo "=== rc ==="
cat /home/builder/hakios/logs/xnu-linux-ufs3.rc 2>/dev/null || echo "(no rc)"
echo
echo "=== tail ==="
tail -6 "$L" 2>/dev/null | cut -c1-130 | sed 's/^/  /'
echo
echo "=== errors ==="
grep -nE 'No rule|Undefined symbols|duplicate symbol|clang: error|error:' "$L" 2>/dev/null | tail -8
echo
echo "=== kernel ==="
ls -la "$R/out/xiaomi-gold/xnu/linux/kernel" 2>/dev/null | sed 's/^/  /'
sha256sum "$R/out/xiaomi-gold/xnu/linux/kernel" 2>/dev/null | sed 's/^/  /'
echo
echo "=== build.json ==="
python3 - "$R/out/xiaomi-gold/xnu/linux/build.json" <<'PY'
import json, sys
d = json.load(open(sys.argv[1]))
print("  success:", d.get("success"))
print("  undefined_symbols:", d.get("undefined_symbols"))
li = d.get("loader_inspection") or {}
print("  loader_inspection status:", li.get("status"), "segments:", li.get("segments"))
PY
