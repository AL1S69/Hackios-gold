#!/bin/bash
# Full verification of the produced XNU kernel: payload receipt, Mach-O shape,
# and which checks the build itself ran.
set -uo pipefail
R=/home/builder/hakios/YukinoXNU
cd "$R" || exit 1
OUT=out/xiaomi-gold/xnu/linux

echo "=== payload.json (container receipt) ==="
python3 -m json.tool "$OUT/payload.json" | sed 's/^/  /'

echo
echo "=== build.json: profile / patches / compiler / loader inspection ==="
python3 - "$OUT/build.json" <<'PY'
import json, sys
d = json.load(open(sys.argv[1]))
print("  success            :", d.get("success"))
print("  profile            :", d.get("profile"))
print("  compiler           :", d.get("compiler"))
print("  undefined_symbols  :", d.get("undefined_symbols"))
print("  hardware_boot_ver  :", d.get("hardware_boot_verified"))
print("  ios_boot_verified  :", d.get("ios_boot_verified"))
li = d.get("loader_inspection") or {}
print("  loader inspection  :")
for k, v in li.items():
    print(f"      {k}: {v}")
print("  device_config      :", d.get("device_config"))
print("  bootstrap_sources  :", len(d.get("bootstrap_sources", {})), "files")
for k in list(d.get("bootstrap_sources", {}))[:8]:
    print("      ", k)
print("  patches applied    :", len(d.get("patches", {})))
PY

echo
echo "=== the kernel's Mach-O load commands (segments / entry) ==="
build/tools/llvm/usr/lib/llvm-18/bin/llvm-objdump --macho --private-headers "$OUT/kernel" 2>/dev/null \
  | grep -E 'cmd LC_SEGMENT_64|segname|vmaddr|vmsize|fileoff|entryoff|LC_UNIXTHREAD|LC_MAIN' | head -40 | sed 's/^/  /'

echo
echo "=== log: the build's own verification steps ==="
grep -nE 'xnu-exporthdrs|firehose-build|xnu-kernel|check-xnu|pack-xnu|loader-inspect|Successful|duplicate' /home/builder/hakios/logs/xnu-linux-6.log | tail -12 | sed 's/^/  /'
