#!/bin/bash
# Verify the gold UFS probe evidence the Track-A agent cited, and check the build.
set -uo pipefail
W=/home/builder/hakios
echo "=== kernel build rc ==="
cat "$W/logs/xnu-linux-ufs3.rc" 2>/dev/null || echo "  (still running)"
tail -3 "$W/logs/xnu-linux-ufs3.log" 2>/dev/null | cut -c1-120 | sed 's/^/  /'
ls -la "$W/YukinoXNU/out/xiaomi-gold/xnu/linux/kernel" 2>/dev/null | sed 's/^/  kernel: /'

echo
echo "=== gold UFS probe evidence (drivers/FIXES-2026-12-06.md:1-30) ==="
F=$(find "$W" -name 'FIXES-2026-12-06.md' 2>/dev/null | head -1)
echo "  file: ${F:-not found}"
[ -n "${F:-}" ] && sed -n '1,30p' "$F" | sed 's/^/  /'

echo
echo "=== HANDOFF.md around the UFS note (line 60-80) ==="
H=$(find "$W" -name 'HANDOFF.md' -path '*hakios*' 2>/dev/null | head -1)
echo "  file: ${H:-not found}"
[ -n "${H:-}" ] && sed -n '60,80p' "$H" | sed 's/^/  /'

echo
echo "=== the gold board package + UFS loader skeleton the agent found ==="
for p in "$W/xnu-kernel-mtk-helio-main/devices/gold/board.toml" \
         "$W/xnu-kernel-mtk-helio-main/loader/ufs.h" \
         "$W/xnu-kernel-mtk-helio-main/loader/ufs_probe.h"; do
    [ -f "$p" ] && echo "  present: $p" || echo "  missing : $p"
done
