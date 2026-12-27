#!/bin/bash
set -uo pipefail
L=/home/builder/hakios/gold-hakios/mtkloader
B=$L/mtkloader.bin

echo "=== does the binary carry our new SD strings? ==="
for s in "SD CMD0" "SD CMD8" "SD ACMD41" "SD card identified" "MT6360 LDO5"; do
    if strings -a "$B" | grep -q "$s"; then echo "  yes: $s"; else echo "  NO : $s"; fi
done

echo
echo "=== and the boot path strings? ==="
for s in "XNU kernel" "Darwin" "ramdisk" "boot-args"; do
    if strings -a "$B" | grep -q "$s"; then echo "  yes: $s"; else echo "  NO : $s"; fi
done

echo
echo "=== entry point from start.S ==="
grep -n 'bl \|b \|ldr' "$L/start.S" | head -12 | sed 's/^/  /'
echo
echo "=== size history ==="
ls -la "$L/mtkloader.bin" | sed 's/^/  now: /'
echo "  earlier non-test build was 148,880 bytes"
