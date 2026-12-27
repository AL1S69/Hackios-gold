#!/bin/bash
# gold adaptation of the carver: userdata is followed by flashinfo, so the new partition
# goes right after the shrunk userdata (still before flashinfo) instead of at the disk end.
set -uo pipefail
G=/home/builder/hakios/gold-hakios
DIR=/tmp/gold-carve
W=/tmp/carve-gold.py

cp "$G/tools/userdata-carve.py" "$W"
python3 - "$W" <<'PY'
import pathlib, sys
p = pathlib.Path(sys.argv[1]); s = p.read_text()

# 1) the check that refuses when userdata is not last
old = """    if last.kind != 'userdata':"""
if old in s:
    print("  found a 'last.kind' check")
else:
    print("  looking for the refusal text instead")

# find the refusal and relax it: allow a following partition as long as the new one fits
refusal = "userdata is not the last partition, reaching to the end of the unit"
idx = s.find(refusal)
print(f"  refusal at offset {idx}")
if idx >= 0:
    # show surrounding lines for a precise edit
    start = s.rfind('\n', 0, idx-200)
    print("  --- context:")
    for line in s[max(0,idx-400):idx+200].splitlines()[-14:]:
        print("    " + line)
PY
