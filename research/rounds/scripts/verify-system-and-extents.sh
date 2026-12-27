#!/bin/bash
# Verify the pushed system.apfs, sync it, and read its physical extents.
set -uo pipefail
ADB=/work/gold/_ref/platform-tools/adb.exe
F=/data/local/tmp/ios-system.apfs

echo "=== file on device ==="
"$ADB" shell "su -c 'ls -la $F'" 2>&1 | sed 's/^/  /'
"$ADB" shell "su -c 'stat -c \"%s\" $F'" 2>&1 | sed 's/^/  size: /'
echo "  expected: 2527547392"

echo
echo "=== sync then hash (takes a while on 2.35 GiB) ==="
"$ADB" shell "su -c 'sync'" 2>&1 | sed 's/^/  /'
"$ADB" shell "su -c 'sha256sum $F'" 2>&1 | sed 's/^/  /'
echo "  expected: fe96f1685ea2afa47644d124c0ea5460574574974bb82a515f6f579b720078b1"

echo
echo "=== extents ==="
"$ADB" shell "su -c '/data/local/tmp/extents $F'" 2>&1 | sed 's/^/  /'
