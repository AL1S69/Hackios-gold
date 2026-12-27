#!/bin/bash
# f2fs FIEMAP semantics: freshly written data can still be in the page cache. Retest
# after sync, and against a file that has been on disk for a while.
set -uo pipefail
WS=/work/gold
ADB=$WS/_ref/platform-tools/adb.exe

echo "=== write 4 MiB, fsync via sync, then fiemap ==="
"$ADB" shell 'su -c "dd if=/dev/zero of=/data/local/tmp/p3.bin bs=1M count=4 2>/dev/null; sync; sleep 1; /data/local/tmp/extents /data/local/tmp/p3.bin"' 2>&1 | sed 's/^/  /'

echo
echo "=== fiemap of an existing file that is already on disk ==="
"$ADB" shell 'su -c "ls -l /data/adb/magisk 2>/dev/null | head -3; find /data/adb -maxdepth 2 -size +1M -type f 2>/dev/null | head -3"' 2>&1 | sed 's/^/  /'
"$ADB" shell 'su -c "f=$(find /data/adb -maxdepth 3 -size +1M -type f 2>/dev/null | head -1); echo file=\$f; [ -n \"\$f\" ] && /data/local/tmp/extents \$f"' 2>&1 | sed 's/^/  /'

echo
echo "=== and against an app APK (surely on disk) ==="
"$ADB" shell 'su -c "f=$(ls /data/app/*/*/base.apk 2>/dev/null | head -1); echo file=\$f; [ -n \"\$f\" ] && /data/local/tmp/extents \$f | head -6"' 2>&1 | sed 's/^/  /'

echo
echo "=== cleanup ==="
"$ADB" shell 'su -c "rm -f /data/local/tmp/p3.bin; echo done"' 2>&1 | sed 's/^/  /'
