#!/bin/bash
# Verify the ufs4 build (with UFS type fix + MTK private registers).
set -uo pipefail
R=/home/builder/hakios/YukinoXNU
L=/home/builder/hakios/logs/xnu-linux-ufs4.log
echo "=== rc ==="; cat /home/builder/hakios/logs/xnu-linux-ufs4.rc 2>/dev/null || echo "(none)"
echo
echo "=== tail ==="; tail -5 "$L" 2>/dev/null | cut -c1-130 | sed 's/^/  /'
echo
echo "=== errors ==="; grep -nE 'error:|Undefined symbols|duplicate symbol' "$L" 2>/dev/null | head -8
echo
echo "=== kernel ==="; ls -la "$R/out/xiaomi-gold/xnu/linux/kernel" 2>/dev/null | sed 's/^/  /'
sha256sum "$R/out/xiaomi-gold/xnu/linux/kernel" 2>/dev/null | sed 's/^/  /'
echo
echo "=== build.json ==="
python3 - "$R/out/xiaomi-gold/xnu/linux/build.json" <<'PY'
import json, sys
d = json.load(open(sys.argv[1]))
print("  success:", d.get("success"))
print("  undefined_symbols:", d.get("undefined_symbols"))
PY
