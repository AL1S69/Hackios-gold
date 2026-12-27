#!/bin/bash
# Push the extent reader (Windows adb needs a Windows source path) and validate on f2fs.
set -uo pipefail
WS=/work/gold
ADB=$WS/_ref/platform-tools/adb.exe
TOOL_WIN='WORKSPACE\hakios-redmi-note-13\scripts\extents'

echo "=== push tool (windows path) ==="
"$ADB" push "$TOOL_WIN" /data/local/tmp/extents 2>&1 | tail -1 | sed 's/^/  /'
"$ADB" shell 'su -c "chmod 755 /data/local/tmp/extents; ls -l /data/local/tmp/extents"' 2>&1 | sed 's/^/  /'

echo
echo "=== 1 MiB probe ==="
"$ADB" shell 'su -c "dd if=/dev/zero of=/data/local/tmp/probe.bin bs=1M count=1 2>/dev/null; /data/local/tmp/extents /data/local/tmp/probe.bin"' 2>&1 | sed 's/^/  /'

echo
echo "=== 4 MiB probe ==="
"$ADB" shell 'su -c "dd if=/dev/zero of=/data/local/tmp/probe2.bin bs=1M count=4 2>/dev/null; /data/local/tmp/extents /data/local/tmp/probe2.bin"' 2>&1 | sed 's/^/  /'

echo
echo "=== cleanup probes ==="
"$ADB" shell 'su -c "rm -f /data/local/tmp/probe.bin /data/local/tmp/probe2.bin; echo done"' 2>&1 | sed 's/^/  /'
