#!/bin/bash
# Is the on-disk vendor kernel actually for gold (MT6833)? And does it carry the
# drivers we will need to mirror for XNU (GIC/PSCI/UFS/PWRAP)?
set -uo pipefail
K=/home/builder/hakios/miui-kernel

echo "=== kernel identity ==="
grep -nE '^(VERSION|PATCHLEVEL|SUBLEVEL|EXTRAVERSION) *=' "$K/Makefile" | head -5 | sed 's/^/  /'
echo "  defconfig candidates (mt6833 / gold / redmi):"
find "$K/arch/arm64/configs" -iname '*6833*' -o -iname '*gold*' 2>/dev/null | head -10 | sed 's/^/    /'

echo
echo "=== MT6833 SoC references ==="
grep -rln 'MT6833\|mt6833\|6833' "$K/arch/arm64/boot/dts" 2>/dev/null | head -8 | sed 's/^/  /'
grep -rln 'gold' "$K/arch/arm64/boot/dts/mediatek" 2>/dev/null | head -8 | sed 's/^/  /'

echo
echo "=== the drivers milestone D needs ==="
for d in drivers/irqchip/irq-gic drivers/firmware/psci drivers/scsi/ufs drivers/watchdog/mtk_wdt drivers/pinctrl; do
    if [ -d "$K/$d" ]; then echo "  present: $d"; else echo "  MISSING: $d"; fi
done

echo
echo "=== PSCI / GIC upstream (if MTK forks them) ==="
grep -rln 'psci_node\|of_psci\|psci_ops' "$K/drivers/firmware" 2>/dev/null | head -3 | sed 's/^/  /'
grep -rn 'mediatek,mt6833' "$K/arch/arm64/boot/dts/mediatek" 2>/dev/null | head -5 | sed 's/^/  /'
