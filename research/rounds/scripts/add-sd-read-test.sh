#!/bin/bash
# The card identifies now. Two finishing touches before the next step:
#   - CSD v2 C_SIZE is bits [69:48], i.e. resp[1][5:0] : resp[2][31:16] -- the parse had the
#     two registers swapped, which is why 29.1 GiB read as 11,693 MB.
#   - read LBA 0 back and print it, so the data path is proven before anything relies on it.
set -uo pipefail
G=/home/builder/hakios/gold-hakios
L=$G/mtkloader

python3 - "$L/sd.h" <<'PY'
import pathlib, sys
p = pathlib.Path(sys.argv[1]); s = p.read_text()
old = """			uint32_t c_size = ((resp[2] & 0x3fu) << 16) | ((resp[1] >> 16) & 0xffffu);"""
new = """			/* CSD v2 C_SIZE = bits [69:48]: resp[1] bits 5:0 are 69:64,
			 * resp[2] bits 31:16 are 63:48. */
			uint32_t c_size = ((resp[1] & 0x3fu) << 16) | ((resp[2] >> 16) & 0xffffu);"""
assert old in s, "c_size parse"
p.write_text(s.replace(old, new, 1))
print("  C_SIZE bits fixed")
PY

echo
echo "=== add an LBA0 read test to the probe ==="
python3 - "$L/mtkloader.c" <<'PY'
import pathlib, sys
p = pathlib.Path(sys.argv[1]); s = p.read_text()
old = """	if (sd_init()) {
		out("  SD card identified: ready to read\\n");
	} else {"""
new = """	if (sd_init()) {
		static uint8_t blk[512] __attribute__((aligned(64)));
		uint32_t *w = (uint32_t *)blk;

		out("  SD card identified: ready to read\\n");
		if (sd_read(0, 1, blk)) {
			out("  SD read LBA0: ");
			out_hex(w[0]);
			out(" ");
			out_hex(w[1]);
			out(" ");
			out_hex(w[2]);
			out(" ");
			out_hex(w[3]);
			out(" signature ");
			out_hex(blk[510] | ((uint32_t)blk[511] << 8));
			out(blk[510] == 0x55 && blk[511] == 0xaa ? " (0x55AA, read path works)" : " (no 0x55AA)");
			out("\\n");
		} else {
			out("  SD read LBA0 failed: ");
			out(msdc_last.what);
			out("\\n");
		}
	} else {"""
assert old in s, "probe sd_init block"
p.write_text(s.replace(old, new, 1))
print("  read test added")
PY

echo
echo "=== build ==="
cd "$L" || exit 1
LD_LLD=$(command -v ld.lld) ./build.sh -DMENU_DEFAULT_XNU=1 -DXNU_ROOT_EMMC=0 -DXNU_CORES=1 -DMSDC_TEST=1 2>&1 | tail -4 | sed 's/^/  /'
ls -la mtkloader.bin | sed 's/^/  /'
