#!/bin/bash
# Push the extent reader and validate it against a small file on f2fs.
set -uo pipefail
WS=/work/gold
ADB=$WS/_ref/platform-tools/adb.exe
TOOL=$WS/scripts/extents

echo "=== push tool ==="
"$ADB" push "$TOOL" /data/local/tmp/extents 2>&1 | tail -1 | sed 's/^/  /'
"$ADB" shell 'chmod 755 /data/local/tmp/extents' 2>&1 | sed 's/^/  /'

echo
echo "=== make a 1 MiB test file on /data and read its extents ==="
"$ADB" shell 'su -c "dd if=/dev/zero of=/data/local/tmp/probe.bin bs=1M count=1 2>/dev/null; echo created"' 2>&1 | sed 's/^/  /'
"$ADB" shell 'su -c "/data/local/tmp/extents /data/local/tmp/probe.bin"' 2>&1 | sed 's/^/  /'

echo
echo "=== a second, larger file (4 MiB) ==="
"$ADB" shell 'su -c "dd if=/dev/zero of=/data/local/tmp/probe2.bin bs=1M count=4 2>/dev/null; echo created"' 2>&1 | sed 's/^/  /'
"$ADB" shell 'su -c "/data/local/tmp/extents /data/local/tmp/probe2.bin"' 2>&1 | sed 's/^/  /'

echo
echo "=== clean up the probes ==="
"$ADB" shell 'su -c "rm -f /data/local/tmp/probe.bin /data/local/tmp/probe2.bin; echo done"' 2>&1 | sed 's/^/  /'
