#!/usr/bin/env bash
# Read root.apfs back with the port's own APFS reader and check that the pieces
# process 1 needs are where the kernel and stage0 expect them.
set -uo pipefail
U=/home/builder/hakios/original-mtk-20F66
APFS=$U/tools/apfs/apfs.py
IMG=$U/userland/root.apfs
cd "$U" || exit 1

echo "== container info =="
python3 "$APFS" info "$IMG" 2>&1 | head -14

echo
echo "== tree =="
python3 "$APFS" tree "$IMG" 2>&1 | head -40

echo
echo "== required paths =="
for p in /sbin/init /bin/child /etc/motd /share/pattern.bin; do
    if python3 "$APFS" stat "$IMG" "$p" >/dev/null 2>&1; then
        printf '%-22s present  ' "$p"
        python3 "$APFS" stat "$IMG" "$p" 2>&1 | tr '\n' ' ' | cut -c1-90
        echo
    else
        printf '%-22s MISSING\n' "$p"
    fi
done

echo
echo "== extracted /sbin/init: is it the static prebuilt one? =="
python3 "$APFS" cat "$IMG" /sbin/init > /tmp/root-init.bin 2>/dev/null
ls -la /tmp/root-init.bin
sha256sum /tmp/root-init.bin "$U/prebuilt/userland/init" 2>/dev/null
printf 'dylinker in extracted init: '
llvm-objdump --macho --private-headers /tmp/root-init.bin 2>/dev/null | grep -c LC_LOAD_DYLINKER || true
