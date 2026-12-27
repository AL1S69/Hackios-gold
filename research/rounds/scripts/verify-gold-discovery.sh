#!/bin/bash
# Guide section 6 checks: the new product is discovered, and its configuration is
# forwarded correctly.
set -uo pipefail
R=/home/builder/hakios/YukinoXNU
cd "$R" || exit 1
export PATH="/home/builder/hakios/gcc13-shim:/usr/local/bin:/usr/bin:/bin:/usr/local/sbin:/usr/sbin:/sbin"

echo "=== 1. ./build.sh --list ==="
./build.sh --list 2>&1 | sed 's/^/  /'

echo
echo "=== 2. dry run: which make command is produced ==="
./build.sh xiaomi-gold debug --dry-run 2>&1 | sed 's/^/  /'

echo
echo "=== 3. the resolved configuration ==="
python3 build/config.py --resolve xiaomi-gold 2>&1 | sed 's/^/  /'
