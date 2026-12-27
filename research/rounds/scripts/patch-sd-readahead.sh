#!/bin/bash
# The per-request cost of a single CMD18+PIO sequence is what caps us at ~0.5 MB/s: APFS asks for
# 32 KB at a time and every ask pays the full command overhead. Read a 128 KB window instead and
# serve the following requests out of it.
set -uo pipefail
F=/home/builder/hakios/gold-hakios/xnu-src-gold/xnu-8796.121.2/bsd/dev/redwood_emmc.c

python3 - "$F" <<'PY'
import pathlib, sys
p = pathlib.Path(sys.argv[1]); s = p.read_text()
if "sd_window" in s:
    print("  already patched"); sys.exit(0)

# window state next to the other SD globals
s = s.replace("static uint64_t sd_bytes_since, sd_ns_since, sd_report_ns;",
              "static uint64_t sd_bytes_since, sd_ns_since, sd_report_ns;\n"
              "/*\n"
              " * Read-ahead: one command fills this window, and the requests that follow are answered\n"
              " * from memory. Without it every 32 KB page-in pays a whole CMD18/PIO/CMD12 sequence,\n"
              " * which measured at 0.5 MB/s -- a gigabyte of dyld cache then took half an hour.\n"
              " */\n"
              "#define SD_WINDOW_BLOCKS 256u          /* 128 KB */\n"
              "static uint8_t sd_window[SD_WINDOW_BLOCKS * 512] __attribute__((aligned(4096)));\n"
              "static uint64_t sd_window_lba = ~0ull;\n"
              "static uint32_t sd_window_blocks;", 1)

# serve from the window in sd_strategy's multi-block path
old = """		if (blocks > SD_MAX_BLOCKS) {
			blocks = SD_MAX_BLOCKS;
		}
		if (!sd_read_retrying(sd_lba + block + done / 512, blocks,
		    (uint32_t *)(void *)(data + done))) {
			error = EIO;
			break;
		}"""
new = """		if (blocks > SD_MAX_BLOCKS) {
			blocks = SD_MAX_BLOCKS;
		}
		{
			uint64_t want_lba = sd_lba + block + done / 512;
			uint32_t want_bytes = blocks * 512;
			uint64_t in_window = (sd_window_lba == ~0ull) ? 0 :
			    (want_lba >= sd_window_lba &&
			     want_lba + blocks <= sd_window_lba + sd_window_blocks);

			if (!in_window) {
				uint32_t span = blocks > SD_WINDOW_BLOCKS ? SD_WINDOW_BLOCKS : blocks;
				uint32_t ask = SD_WINDOW_BLOCKS;

				if (want_lba + ask > sd_lba + sd_blocks) {
					ask = (uint32_t)((sd_lba + sd_blocks) - want_lba);
				}
				if (ask < span) {
					ask = span;
				}
				if (sd_read_retrying(want_lba, ask, (uint32_t *)(void *)sd_window)) {
					sd_window_lba = want_lba;
					sd_window_blocks = ask;
					in_window = 1;
				} else if (sd_read_retrying(want_lba, blocks,
				    (uint32_t *)(void *)(data + done))) {
					/* the window read failed but the plain one worked */
					done += want_bytes;
					continue;
				} else {
					error = EIO;
					break;
				}
			}
			if (in_window) {
				memcpy(data + done, sd_window + (want_lba - sd_window_lba) * 512, want_bytes);
				done += want_bytes;
				continue;
			}
		}
		if (!sd_read_retrying(sd_lba + block + done / 512, blocks,
		    (uint32_t *)(void *)(data + done))) {
			error = EIO;
			break;
		}"""
assert old in s, "strategy read block"
s = s.replace(old, new, 1)
p.write_text(s)
print("  read-ahead window added (128 KB)")
PY

echo
echo "=== the new path ==="
grep -n -A6 'sd_window\[want_lba' "$F" 2>/dev/null | head -12 | sed 's/^/  /'
grep -n 'SD_WINDOW_BLOCKS' "$F" | sed 's/^/  /'
