#!/bin/bash
# The window must only help sequential reads. iOS boot ends with tens of thousands of 4 KB random
# metadata reads; turning each of them into a 128 KB read amplifies the work 32x, which is what the
# 630 KB/s phase and the long silence were. Detect sequential access; read random requests directly.
set -uo pipefail
F=/home/builder/hakios/gold-hakios/xnu-src-gold/xnu-8796.121.2/bsd/dev/redwood_emmc.c

python3 - "$F" <<'PY'
import pathlib, sys
p = pathlib.Path(sys.argv[1]); s = p.read_text()

if "sd_sequential" in s:
    print("  already patched"); sys.exit(0)

# sequential tracking state
s = s.replace("static uint64_t sd_window_lba = ~0ull;\nstatic uint32_t sd_window_blocks;",
              "static uint64_t sd_window_lba = ~0ull;\n"
              "static uint32_t sd_window_blocks;\n"
              "/* where the last request ended: the next one at that LBA is sequential */\n"
              "static uint64_t sd_next_lba = ~0ull;", 1)

# gate the window on sequential access
old = """			if (!in_window) {
				uint32_t span = blocks > SD_WINDOW_BLOCKS ? SD_WINDOW_BLOCKS : blocks;"""
new = """			int sequential = (sd_next_lba == want_lba);
			uint64_t want_end = want_lba + blocks;

			sd_next_lba = want_end;
			if (!in_window && !sequential) {
				/*
				 * A random read: do just what was asked for. Filling the 128 KB window
				 * here would read 32x more than the caller wants, and the boot's last
				 * minutes are nothing but 4 KB metadata reads.
				 */
				if (!sd_read_retrying(want_lba, blocks,
				    (uint32_t *)(void *)(data + done))) {
					error = EIO;
					break;
				}
				sd_window_lba = ~0ull;
				done += want_bytes;
				continue;
			}
			if (!in_window) {
				uint32_t span = blocks > SD_WINDOW_BLOCKS ? SD_WINDOW_BLOCKS : blocks;"""
assert old in s, "window gate"
s = s.replace(old, new, 1)
p.write_text(s)
print("  adaptive read-ahead: sequential only")
PY

echo "=== the gate ==="
grep -n -A10 'A random read: do just what was asked' "$F" | head -14 | sed 's/^/  /'

echo
echo "=== rebuild ==="
pkill -f 'xnu-build.sh' 2>/dev/null
sleep 2
nohup setsid /home/builder/run-kernel.sh >/dev/null 2>&1 &
sleep 3
echo "  started"
