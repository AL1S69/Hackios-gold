#!/usr/bin/env bash
# Check the system image's contract with the loader and stage0, and that the dyld
# shared cache it must carry is actually in it.
set -uo pipefail
U=/home/builder/hakios/original-mtk-20F66
APFS=$U/tools/apfs/apfs.py
IMG=$U/userland/system.apfs
cd "$U" || exit 1

echo "== container =="
python3 "$APFS" info "$IMG" 2>&1 | head -12

echo
echo "== the pieces that decide whether the boot works =="
for p in /sbin/launchd /sbin/launchd.ios /redwood /System/Library/LaunchDaemons \
         /System/Cryptexes/OS /System/Cryptexes/App /private/var /Applications /usr/lib; do
    if python3 "$APFS" stat "$IMG" "$p" >/dev/null 2>&1; then
        line=$(python3 "$APFS" stat "$IMG" "$p" 2>&1 | tr '\n' ' ')
        printf '%-34s present  %s\n' "$p" "$(echo "$line" | grep -oE 'mode +[0-7]+ \([^)]*\)' | head -1)"
    else
        printf '%-34s MISSING\n' "$p"
    fi
done

echo
echo "== /sbin/launchd must be stage0 (static), launchd.ios the real one (dylinker) =="
python3 "$APFS" cat "$IMG" /sbin/launchd > /tmp/sys-launchd.bin 2>/dev/null
python3 "$APFS" cat "$IMG" /sbin/launchd.ios > /tmp/sys-launchd-ios.bin 2>/dev/null
ls -la /tmp/sys-launchd.bin /tmp/sys-launchd-ios.bin 2>/dev/null
printf 'launchd     sha256 '; sha256sum /tmp/sys-launchd.bin 2>/dev/null | cut -d' ' -f1
printf 'stage0      sha256 '; sha256sum "$U/prebuilt/userland/stage0" 2>/dev/null | cut -d' ' -f1
printf 'launchd     dylinker count: '; llvm-objdump --macho --private-headers /tmp/sys-launchd.bin 2>/dev/null | grep -c LC_LOAD_DYLINKER
printf 'launchd.ios dylinker count: '; llvm-objdump --macho --private-headers /tmp/sys-launchd-ios.bin 2>/dev/null | grep -c LC_LOAD_DYLINKER

echo
echo "== dyld shared cache inside the image =="
python3 "$APFS" ls "$IMG" /System/Cryptexes/OS/System/Library/Caches/com.apple.dyld 2>&1 | head -6
python3 "$APFS" ls "$IMG" /System/Cryptexes/OS/System/Library/Caches/com.apple.dyld 2>&1 | wc -l
