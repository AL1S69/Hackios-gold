#!/bin/bash
# Verify the two kernels really differ where intended, and summarise.
set -uo pipefail
O=/home/builder/hakios/gold-hakios/out-kernels
T=/home/builder/hakios/gold-hakios/build/tools/xnu-linux/bin

echo "=== both kernels ==="
for k in "$O/mach.baseline.bcm2837" "$O/mach.gold.bcm2837"; do
    printf "  %-45s %10s  " "$(basename "$k")" "$(stat -c %s "$k")"
    sha256sum "$k" | cut -d' ' -f1
done

echo
echo "=== the gold marker string (PMIC keys readout) ==="
for k in "$O/mach.baseline.bcm2837" "$O/mach.gold.bcm2837"; do
    n=$(strings "$k" 2>/dev/null | grep -c 'goldkeys: PWRAP TOPSTATUS')
    printf "  %-45s goldkeys string: %s\n" "$(basename "$k")" "$n"
done

echo
echo "=== UFS controller address referenced in each (disassembly check) ==="
for k in "$O/mach.baseline.bcm2837" "$O/mach.gold.bcm2837"; do
    echo "  --- $(basename "$k"):"
    "$T/arm64-apple-darwin22-otool" -tV "$k" 2>/dev/null | grep -cE '0x11270000' | sed 's/^/    0x11270000 refs: /'
    "$T/arm64-apple-darwin22-otool" -tV "$k" 2>/dev/null | grep -cE '0x112b0000' | sed 's/^/    0x112b0000 refs: /'
done

echo
echo "=== final inventory ==="
ls -la "$O" | sed 's/^/  /'
