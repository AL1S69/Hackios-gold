#!/usr/bin/env bash
# Confirm the rebuilt system image carries the Procursus prefix and Sileo.
set -uo pipefail
U=/home/builder/hakios/original-mtk-20F66
APFS=$U/tools/apfs/apfs.py
IMG=$U/userland/system.apfs
cd "$U" || exit 1

echo "== container =="
python3 "$APFS" info "$IMG" 2>&1 | head -10

echo
echo "== jailbreak prefix inside the image =="
for p in /jb /jb/Applications/Sileo.app /jb/Applications/Sileo.app/Sileo \
         /jb/Applications/Sileo.app/giveMeRoot /jb/usr/bin/apt /jb/usr/bin/dpkg \
         /jb/usr/lib/TweakInject /jb/usr/lib/libellekit.dylib; do
    if python3 "$APFS" stat "$IMG" "$p" >/dev/null 2>&1; then
        printf '%-42s present\n' "$p"
    else
        printf '%-42s - (not checked/likely absent)\n' "$p"
    fi
done

echo
echo "== Sileo binary is arm64 and arm64e-capable =="
python3 "$APFS" cat "$IMG" /jb/Applications/Sileo.app/Sileo > /tmp/sileo-bin 2>/dev/null
[ -s /tmp/sileo-bin ] && { ls -la /tmp/sileo-bin; file /tmp/sileo-bin; }

echo
echo "== /sbin/launchd is still stage0 =="
python3 "$APFS" cat "$IMG" /sbin/launchd > /tmp/sys-launchd2.bin 2>/dev/null
sha256sum /tmp/sys-launchd2.bin "$U/prebuilt/userland/stage0" 2>/dev/null

echo
echo "== dyld cache still inside =="
python3 "$APFS" ls "$IMG" /System/Cryptexes/OS/System/Library/Caches/com.apple.dyld 2>&1 | wc -l
