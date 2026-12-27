#!/usr/bin/env python3
"""Finish the SD logger redesign: place it after SD definitions, add header recovery, and remove late init."""
from pathlib import Path
import sys

emmc = Path(sys.argv[1])
input_c = Path(sys.argv[2])
s = emmc.read_text()
start_marker = "/* ---------------------------------------------------------------------------------------------\n * Persistent console log to the SD card (gold)."
end_marker = "/* (The custom on-screen console was removed:"
start = s.index(start_marker)
end = s.index(end_marker, start)
block = s[start:end]
# Remove dead globals/helper and fix the status response stack overwrite.
block = block.replace("#define SDLOG_MSDC1_PHYS       0x11240000u\n", "")
block = block.replace("static uint64_t sdlog_rca;\n", "")
block = block.replace("static uint64_t sdlog_io_cursor;\n", "")
# Remove the erroneous standalone snapshot helper: it was unused and copied arbitrary max bytes into 512 B.
snap_start = block.find("/* Copy one bounded chunk out of the producer ring. No SD lock is held. */")
if snap_start >= 0:
    snap_end = block.index("static void\nsdlog_thread_call", snap_start)
    block = block[:snap_start] + block[snap_end:]
# Add sector reader and recovery immediately before the worker callback.
worker_marker = "static void\nsdlog_thread_call"
read_recover = r'''/* Read a sector through the normal SD command path; caller holds sd_lock. */
static bool
sdlog_read_sector_locked(uint64_t lba, uint8_t *dst)
{
	return sd_read_blocks(lba, 1, (uint32_t *)(void *)dst);
}

/* Resume the byte sequence from the newest valid alternating commit header. */
static void
sdlog_recover_locked(void)
{
	struct sdlog_header a, b;
	bool va, vb;

	bzero(&a, sizeof(a));
	bzero(&b, sizeof(b));
	va = sdlog_read_sector_locked(SDLOG_LBA_START, sdlog_header_sector) &&
	    sdlog_header_valid(sdlog_header_sector, &a);
	vb = sdlog_read_sector_locked(SDLOG_LBA_START + 1, sdlog_header_sector) &&
	    sdlog_header_valid(sdlog_header_sector, &b);
	if (va || vb) {
		const struct sdlog_header *h = (!vb || (va && a.flush_sequence >= b.flush_sequence)) ? &a : &b;

		sdlog_flush_sequence = h->flush_sequence;
		sdlog_total_bytes = h->committed_bytes;
		sdlog_flushed_bytes = h->committed_bytes;
		printf("sdlog: recovered commit #%llu, %llu bytes, previous boot %#llx\n",
		    h->flush_sequence, h->committed_bytes, h->boot_id);
	} else {
		sdlog_total_bytes = 0;
		sdlog_flushed_bytes = 0;
		sdlog_flush_sequence = 0;
		printf("sdlog: no valid header, starting a fresh log\n");
	}
	sdlog_boot_id = mach_absolute_time() ^ (uint64_t)(uintptr_t)&sdlog_ring;
}

'''
assert worker_marker in block
block = block.replace(worker_marker, read_recover + worker_marker, 1)
# Give the worker a smaller SD-lock hold and remove unused `sdlog_card_ready` checks unaffected.
block = block.replace("#define SDLOG_BATCH_SECTORS    16u", "#define SDLOG_BATCH_SECTORS    4u")
# Make writer locals type-safe for sd_cmd's unsigned-long response.
block = block.replace("\tuint32_t status = 0;\n\tuint32_t left = 512 / 4;", "\tuint32_t status = 0;\n\tunsigned long response = 0;\n\tuint32_t left = 512 / 4;", 1)
block = block.replace("\tif (!sd_cmd(13, (uint32_t)(sdlog_rca << 16), CMD_RSP_R1, (unsigned long *)&status)) {\n\t\treturn false;\n\t}\n\treturn true;",
                      "\tif (!sd_cmd(13, sd_rca << 16, CMD_RSP_R1, &response)) {\n\t\treturn false;\n\t}\n\t/* R1 current_state=TRAN (4), READY_FOR_DATA=1. */\n\treturn ((response >> 9) & 0xf) == 4 && (response & (1u << 8));", 1)
# Robust worker start: recover headers while owning same MSDC lock; seed a unique per-boot ID; callbacks drain batches.
old_start = '''\tif (sdlog_worker_started || !sdlog_card_ready) {
		return;
	}
	sdlog_call = thread_call_allocate(sdlog_thread_call, NULL);'''
new_start = '''\tif (sdlog_worker_started || !sd_card_ready || !sd_msdc) {
		return;
	}
	lck_mtx_lock(&sd_lock);
	sdlog_recover_locked();
	lck_mtx_unlock(&sd_lock);
	sdlog_call = thread_call_allocate(sdlog_thread_call, NULL);'''
assert old_start in block
block = block.replace(old_start, new_start, 1)
# callback-dropped count is updated atomically outside producer lock.
block = block.replace("*dropped_out = sdlog_dropped_bytes + sdlog_callback_drops;",
                      "*dropped_out = sdlog_dropped_bytes + os_atomic_load(&sdlog_callback_drops, relaxed);")
block = block.replace("sdlog_dropped_bytes + sdlog_callback_drops;",
                      "sdlog_dropped_bytes + os_atomic_load(&sdlog_callback_drops, relaxed);")
# Rewrite worker snapshot/copy to avoid stale oldest and prevent ring overwrite during copy.
old_copy = '''\t\t\tlck_spin_lock(&sdlog_ring_lock);
			for (uint32_t i = 0; i < 512; i++) {
				sdlog_sector[i] = sdlog_ring[(pos + i) % SDLOG_RAM_BYTES];
			}
			lck_spin_unlock(&sdlog_ring_lock);'''
new_copy = '''\t\t\tlck_spin_lock(&sdlog_ring_lock);
			uint64_t now_total = sdlog_total_bytes;
			uint64_t now_oldest = now_total > SDLOG_RAM_BYTES ? now_total - SDLOG_RAM_BYTES : 0;
			if (pos < now_oldest) {
				sdlog_dropped_bytes += ((now_oldest + 511) & ~511ull) - pos;
				pos = (now_oldest + 511) & ~511ull;
				sdlog_flushed_bytes = pos;
				ring_sector = (pos / 512) % SDLOG_RING_SECTORS;
			}
			if (pos + 512 > now_total) {
				lck_spin_unlock(&sdlog_ring_lock);
				break;
			}
			for (uint32_t i = 0; i < 512; i++) {
				sdlog_sector[i] = sdlog_ring[(pos + i) % SDLOG_RAM_BYTES];
			}
			lck_spin_unlock(&sdlog_ring_lock);'''
assert old_copy in block, "worker ring-copy section not found"
block = block.replace(old_copy, new_copy, 1)
# Avoid overflow in header validation range cap.
# Remove logger block from old location and append after all SD globals/functions, after redwood_sd_devfs.
s = s[:start] + s[end:]
s = s.rstrip() + "\n\n" + block + "\n"
# Remove logger init from redwood_input_init; root path owns early init after identify, before mount reads.
si = input_c.read_text()
old_init = '''\t{
		extern void redwood_sdlog_init(void);
		extern void redwood_fbcon_init(void);
		redwood_fbcon_init();
		redwood_sdlog_init();
	}'''
new_init = '''\t{
		extern void redwood_fbcon_init(void);
		redwood_fbcon_init();
	}'''
if old_init in si:
    si = si.replace(old_init, new_init, 1)
else:
    # tolerate earlier format variations but ensure the late SD logger call is gone
    si = si.replace("\t\textern void redwood_sdlog_init(void);\n", "")
    si = si.replace("\t\tredwood_sdlog_init();\n", "")
input_c.write_text(si)
emmc.write_text(s)
print("Logger moved after SD implementation; shared-lock worker/RCA/header recovery fixes applied; late input init removed.")
