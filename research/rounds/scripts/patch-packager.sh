#!/bin/bash
# Let the packager carry the run table, generate it from the captured extents, and pack
# the image: system.apfs from UFS runs becomes md0, root.apfs rides along as md1.
set -uo pipefail
G=/home/builder/hakios/gold-hakios
WS=/work/gold
P=$G/bootchain/pack_xaga.py

echo "=== 1) patch pack_xaga.py ==="
python3 - "$P" <<'PY'
import pathlib, sys
p = pathlib.Path(sys.argv[1]); s = p.read_text()

# build_image: accept the optional run table and add it as an XNUP entry
old = """def build_image(base: bytes, android_boot: bytes, loader: bytes,
                kernel: bytes, ramdisk: bytes, flashboot: bytes) -> tuple[bytes, dict]:"""
new = """def build_image(base: bytes, android_boot: bytes, loader: bytes,
                kernel: bytes, ramdisk: bytes, flashboot: bytes,
                ufs_runs: bytes | None = None) -> tuple[bytes, dict]:"""
assert old in s, "build_image signature"
s = s.replace(old, new, 1)

old = """    payload = encode_xnup([
        ("kernel", kernel),
        ("ramdisk", ramdisk),
        ("flashboot", flashboot),
    ])"""
new = """    entries = [
        ("kernel", kernel),
        ("ramdisk", ramdisk),
        ("flashboot", flashboot),
    ]
    if ufs_runs is not None:
        # where the system image lives on the flash: u32 count, then count x {u64, u64}
        entries.append(("ufs", ufs_runs))
    payload = encode_xnup(entries)"""
assert old in s, "payload entries"
s = s.replace(old, new, 1)

# argument
old = '    p.add_argument("--out", type=Path, required=True'
new = ('    p.add_argument("--ufs-runs", type=Path,\n'
       '                   help="run table of the system image on the flash (read by the loader)")\n'
       '    p.add_argument("--out", type=Path, required=True')
assert old in s, "out argument"
s = s.replace(old, new, 1)
p.write_text(s)
print("  pack_xaga.py patched (argument added)")
PY

echo
echo "=== 2) find how main() calls build_image ==="
grep -n 'build_image(' "$P" | sed 's/^/  /'
grep -n -A6 'image, notes = build_image' "$P" | head -12 | sed 's/^/  /'
