#!/usr/bin/env bash
# fetch-from-ipsw.py reads the IPSW's zip directory with a Range request and
# then fetches members. Check the exact version the pinned upstream uses is
# self-contained (no missing imports) before the 4.7 GB transfer finishes.
set -uo pipefail
U=/home/builder/hakios/original-mtk-20F66
F=$U/ios165/fetch-from-ipsw.py

echo "== imports =="
grep -nE '^(import|from) ' "$F"

echo
echo "== syntax check =="
python3 -m py_compile "$F" && echo "py_compile OK"

echo
echo "== usage line =="
sed -n '1,12p' "$F"
