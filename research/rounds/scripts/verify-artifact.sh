#!/usr/bin/env bash
# Unpack the phone-side artifact, verify its own checksums, and check the chain
# in boot_a.img before anything is flashed.
set -uo pipefail
D=/home/builder/hakios/artifact
TAR=/mnt/c/Users/builder/Desktop/HakiOS-gold-boot-2026-12-05.tar.gz
WS=/work/gold

rm -rf "$D"; mkdir -p "$D"
tar -xzf "$TAR" -C "$D" --no-same-owner

cd "$D/hakios-gold" || exit 1
echo "== files =="
find . -type f -printf '%-40p %10s\n' | sort

echo
echo "== SHA256SUMS (declared) =="
cat SHA256SUMS

echo
echo "== verify =="
sha256sum -c SHA256SUMS 2>&1 | tail -12

echo
echo "== kernel hash (expect 816f3e63b33724832c6541c8eac2f24050cbed9404373517265bd434c9b5c81d) =="
sha256sum 内核/mach.development.bcm2837

echo
echo "== chain pre-flight on boot_a.img =="
python3 "$WS/scripts/verify-chain.py" 镜像/boot_a.img

echo
echo "== boot image header =="
python3 "$WS/scripts/inspect-boot.py" 镜像/boot_a.img

echo
echo "== 使用说明.md =="
cat 使用说明.md
