#!/usr/bin/env python3
"""Only flush complete sectors; commit once per bounded batch, not per sector."""
from pathlib import Path
import sys
p=Path(sys.argv[1]); s=p.read_text()
s=s.replace('#define SDLOG_BATCH_SECTORS    16u', '#define SDLOG_BATCH_SECTORS    4u')
start=s.index('static void\nsdlog_thread_call(')
end=s.index('\nstatic void\nsdlog_start(', start)
new=r'''static void
sdlog_thread_call(__unused thread_call_param_t p0, __unused thread_call_param_t p1)
{
	uint32_t deadline;
	if (!sdlog_enabled) {
		return;
	}
	lck_mtx_lock(&sd_lock);
	uint32_t written = 0;
	uint64_t batch_end = sdlog_flushed_bytes;
	while (written < SDLOG_BATCH_SECTORS) {
		uint64_t total, oldest, pos;
		lck_spin_lock(&sdlog_ring_lock);
		total = sdlog_total_bytes;
		oldest = total > SDLOG_RAM_BYTES ? total - SDLOG_RAM_BYTES : 0;
		pos = batch_end;
		if (pos < oldest) {
			uint64_t advance = (oldest + 511u) & ~511ull;
			sdlog_dropped_bytes += advance - pos;
			pos = advance;
			batch_end = advance;
		}
		/* Keep the incomplete tail in RAM. At a crash at most 511 trailing bytes are lost. */
		if (pos + 512 > total) {
			lck_spin_unlock(&sdlog_ring_lock);
			break;
		}
		for (uint32_t i = 0; i < 512; i++) {
			sdlog_sector[i] = sdlog_ring[(pos + i) % SDLOG_RAM_BYTES];
		}
		lck_spin_unlock(&sdlog_ring_lock);
		uint64_t ring_sector = ((sdlog_disk_base + pos) / 512u) % SDLOG_RING_SECTORS;
		if (!sdlog_write_sector_locked(SDLOG_LBA_START + 2u + ring_sector, sdlog_sector)) {
			sdlog_last_io_error++;
			sdlog_enabled = false;       /* never spin on a dead card; root device stays usable */
			break;
		}
		batch_end = pos + 512;
		written++;
	}
	if (batch_end > sdlog_flushed_bytes && sdlog_enabled) {
		uint64_t dropped;
		lck_spin_lock(&sdlog_ring_lock);
		dropped = sdlog_dropped_bytes + os_atomic_load(&sdlog_callback_drops, relaxed);
		lck_spin_unlock(&sdlog_ring_lock);
		/* Commit only the successfully written whole-sector prefix, once per batch. */
		if (sdlog_commit_header_locked(sdlog_disk_base + batch_end, dropped)) {
			sdlog_flushed_bytes = batch_end;
		} else {
			sdlog_last_io_error++;
			sdlog_enabled = false;
		}
	}
	lck_mtx_unlock(&sd_lock);
	if (sdlog_enabled) {
		clock_interval_to_deadline(SDLOG_PERIOD_MS, NSEC_PER_MSEC, &deadline);
		thread_call_enter_delayed(sdlog_call, deadline);
	}
}
'''
s=s[:start]+new+s[end:]
p.write_text(s)
print('worker now flushes whole sectors only, max four per tick, header commit once per successful batch')
