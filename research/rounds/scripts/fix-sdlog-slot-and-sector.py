#!/usr/bin/env python3
from pathlib import Path
import sys
p=Path(sys.argv[1]); s=p.read_text()
# Assign disjoint 1 MiB slots (not overlapping half-slots).
s=s.replace('''		sdlog_session_start_sector = (last->session_start_sector + SDLOG_SESSION_SECTORS) %
		    (SDLOG_SESSION_COUNT * SDLOG_SESSION_SECTORS);''','''		sdlog_session_start_sector = (last->session_start_sector + SDLOG_SESSION_SECTORS) %
		    (SDLOG_SESSION_COUNT * SDLOG_SESSION_SECTORS);''') # explicit sanity anchor; formula already full size in v5
# Current v5 formula was already + SDLOG_SESSION_SECTORS; ensure no stale *1024 arithmetic.
if '* 1024u' in s:
    raise SystemExit('unexpected overlapping slot formula remains')
# Header's retained range must reflect per-session RAM retention, not whole disk capacity.
s=s.replace('header->retained_start = committed > SDLOG_DATA_BYTES ? committed - SDLOG_DATA_BYTES : 0;',
            'header->retained_start = committed > SDLOG_RAM_BYTES ? committed - SDLOG_RAM_BYTES : 0;')
# Replace partial sector write loop body with full sectors only. This prevents each 250 ms partial
# write from clobbering the previous sector prefix when the next callback rewrites that sector.
start=s.index('static void\nsdlog_thread_call(')
end=s.index('\nstatic void\nsdlog_start(',start)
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
		pos = sdlog_flushed_bytes;
		if (pos < oldest) {
			uint64_t advance = (oldest + 511u) & ~511ull;
			sdlog_dropped_bytes += advance - pos;
			sdlog_retained_start = advance;
			sdlog_flushed_bytes = batch_end = pos = advance;
		}
		/* Only commit aligned, complete sectors. The final <=511 bytes remain in RAM. */
		if ((pos & 511u) != 0 || pos + 512u > total) {
			lck_spin_unlock(&sdlog_ring_lock);
			break;
		}
		bcopy(&sdlog_ring[pos % SDLOG_RAM_BYTES], sdlog_sector, 512);
		lck_spin_unlock(&sdlog_ring_lock);
		uint32_t data_index = (uint32_t)((pos / 512u) % SDLOG_SESSION_SECTORS);
		uint64_t lba = SDLOG_LBA_START + SDLOG_HEADER_COPIES +
		    sdlog_session_start_sector + data_index;
		if (!sdlog_write_sector_locked(lba, sdlog_sector)) {
			sdlog_last_io_error++;
			sdlog_enabled = false;
			break;
		}
		batch_end = pos + 512u;
		written++;
	}
	if (written && sdlog_enabled) {
		uint64_t dropped;
		lck_spin_lock(&sdlog_ring_lock);
		dropped = sdlog_dropped_bytes + os_atomic_load(&sdlog_callback_drops, relaxed);
		lck_spin_unlock(&sdlog_ring_lock);
		if (!sdlog_commit_header_locked(batch_end, dropped)) {
			sdlog_last_io_error++;
			sdlog_enabled = false;
		} else {
			sdlog_flushed_bytes = batch_end;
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
print('fixed per-boot slot stride and only commits full aligned sectors; no partial-sector overwrite')
