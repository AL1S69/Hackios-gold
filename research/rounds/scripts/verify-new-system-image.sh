#!/bin/bash
# Does the new image have what the previous one lacked?
set -uo pipefail
G=/home/builder/hakios/gold-hakios
AP=$G/tools/apfs/apfs.py
IMG=$G/userland/system.apfs

echo "=== container ==="
python3 "$AP" info "$IMG" 2>/dev/null | sed -n '1,3p;/volumes:/,+2p' | sed 's/^/  /'

echo
echo "=== the three things that matter ==="
for p in /sbin/launchd /sbin/launchd.ios /System/Cryptexes/OS/System/Library/Caches/com.apple.dyld/dyld_shared_cache_arm64 /usr/lib/dyld; do
    out=$(python3 "$AP" stat "$IMG" "$p" 2>&1 | head -4)
    if echo "$out" | grep -q 'no such path'; then
        echo "  MISSING  $p"
    else
        size=$(echo "$out" | awk '/size/ {print $2; exit}')
        echo "  ok  $p  ($size bytes)"
    fi
done

echo
echo "=== the Caches link that makes dyld find the cache ==="
python3 "$AP" ls "$IMG" /System/Library 2>/dev/null | grep -E '^l.*Caches|Caches' | head -3 | sed 's/^/  /'

echo
echo "=== dsc files inside the cryptex path ==="
python3 "$AP" ls "$IMG" /System/Cryptexes/OS/System/Library/Caches/com.apple.dyld 2>/dev/null | head -6 | sed 's/^/  /'
