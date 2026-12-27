#!/usr/bin/env python3
"""Complete and correct the SD logger rewrite before attempting a build."""
from pathlib import Path
import sys
p=Path(sys.argv[1]); s=p.read_text()

# Add missing header validator before the reader.
marker='/* Read a sector through the normal SD command path; caller holds sd_lock. */'
if 'sdlog_header_valid(const uint8_t' not in s:
    validator=r'''static bool
sdlog_header_valid(const uint8_t *sector, struct sdlog_header *out)
{
	struct sdlog_header h;
	uint32_t crc;

	bcopy(sector, &h, sizeof(h));
	if (bcmp(h.magic, SDLOG_MAGIC, sizeof(h.magic)) != 0 ||
	    h.version != SDLOG_VERSION || h.header_bytes != sizeof(h)) {
		return false;
	}
	crc = h.crc32;
	h.crc32 = 0;
	if (sdlog_crc32((const uint8_t *)&h, sizeof(h)) != crc ||
	    (h.committed_bytes & 511u) != 0 || h.committed_bytes > (1ull << 60)) {
		return false;
	}
	*out = h;
	return true;
}

'''
    assert marker in s
    s=s.replace(marker, validator+marker,1)

# Keep disk absolute stream base distinct from this boot's RAM ring indexes.
if 'static uint64_t sdlog_disk_base;' not in s:
    s=s.replace('static uint64_t sdlog_total_bytes;','static uint64_t sdlog_total_bytes;       /* current boot RAM-ring byte position */\nstatic uint64_t sdlog_disk_base;         /* prior committed stream bytes from disk header */',1)
# Header recovery should set only the on-disk base, never the current RAM-ring position.
s=s.replace('''		sdlog_total_bytes = h->committed_bytes;
		sdlog_flushed_bytes = h->committed_bytes;''','''		sdlog_disk_base = h->committed_bytes;
		sdlog_flushed_bytes = 0;''',1)
s=s.replace('''		sdlog_total_bytes = 0;
		sdlog_flushed_bytes = 0;''','''		sdlog_disk_base = 0;
		sdlog_flushed_bytes = 0;''',1)
# Ring cursor is local to boot; disk wrap uses persisted stream position.
s=s.replace('uint64_t ring_sector = (pos / 512) % SDLOG_RING_SECTORS;',
            'uint64_t ring_sector = ((sdlog_disk_base + pos) / 512) % SDLOG_RING_SECTORS;')
s=s.replace('ring_sector = (ring_base / 512) % SDLOG_RING_SECTORS;',
            'ring_sector = ((sdlog_disk_base + ring_base) / 512) % SDLOG_RING_SECTORS;')
s=s.replace('sdlog_commit_header_locked(sdlog_flushed_bytes, dropped)',
            'sdlog_commit_header_locked(sdlog_disk_base + sdlog_flushed_bytes, dropped)',1)
# Account for early bytes overwritten before logger can start; round the cursor to sector boundary.
s=s.replace('''	if (sdlog_total_bytes > SDLOG_RAM_BYTES) {
		sdlog_flushed_bytes = sdlog_total_bytes - SDLOG_RAM_BYTES;
	}''','''	if (sdlog_total_bytes > SDLOG_RAM_BYTES) {
		sdlog_flushed_bytes = (sdlog_total_bytes - SDLOG_RAM_BYTES + 511) & ~511ull;
		sdlog_dropped_bytes += sdlog_flushed_bytes;
	}''',1)
# Remove unused helper if any; it's unsafe because it can copy up to max into a fixed 512B sector.
a=s.find('/* Copy one bounded chunk out of the producer ring. No SD lock is held. */')
if a>=0:
    b=s.index('static void\nsdlog_thread_call',a)
    s=s[:a]+s[b:]
# Fix type punning and wait for card's ready/transfer R1 status after a write.
old='''	/* CMD13 is RCA-addressed, not arg=0: check the card is back in TRANSFER and ready. */
	if (!sd_cmd(13, sd_rca << 16, CMD_RSP_R1, &response)) {
		return false;
	}
	/* R1 current_state=TRAN (4), READY_FOR_DATA=1. */
	return ((response >> 9) & 0xf) == 4 && (response & (1u << 8));'''
new='''	/* CMD13 is RCA-addressed; wait up to 500 ms for the card's internal write to finish. */
	for (uint32_t retry = 0; retry < 500; retry++) {
		if (!sd_cmd(13, sd_rca << 16, CMD_RSP_R1, &response)) {
			return false;
		}
		/* R1 current_state=TRAN (4), READY_FOR_DATA=1. */
		if (((response >> 9) & 0xf) == 4 && (response & (1u << 8))) {
			return true;
		}
		delay(1000);
	}
	return false;'''
if old in s: s=s.replace(old,new,1)

p.write_text(s)
print('completed missing validator, fixed per-boot vs on-disk sequence, bounded CMD13 ready wait')
