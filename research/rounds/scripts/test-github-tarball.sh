#!/bin/bash
# GitHub answers here (200), so fetch the tag tarball for real (no range request this time) and
# measure. Then prepare the tree by hand: mk-mesa.sh skips download+patching when the directory
# already carries the patches' stamp.
set -uo pipefail
TMP=/tmp/mesa-gh2
mkdir -p "$TMP"
URL="https://github.com/mesa3d/mesa/archive/refs/tags/mesa-25.0.7.tar.gz"
TAR="$TMP/mesa-25.0.7.tar.gz"

echo "=== timed download (30 s cap) ==="
rm -f "$TAR"
timeout 30 curl -L --fail -o "$TAR" "$URL" 2>/dev/null || true
sz=$(stat -c %s "$TAR" 2>/dev/null || echo 0)
echo "  got $sz bytes in up to 30 s  (~$((sz / 30 / 1024)) KB/s)"
echo "  complete? $(tar tzf "$TAR" >/dev/null 2>&1 && echo yes || echo no)"
