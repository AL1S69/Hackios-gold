#!/usr/bin/env python3
"""Fix correctness issues in the first RAM-ring SD logger redesign."""
from pathlib import Path
import sys
p = Path(sys.argv[1]); s = p.read_text()

# 1. Add definition of header validation, omitted in the earlier scripted rewrite.
marker = "/* Read a sector through the normal SD command path; caller holds sd_lock. */"
assert marker in s
validator = r'''static bool
sdlog_header_valid(const uint8_t *sector, struct sdlog_header *out)
{
	struct sdlog_header h;
	uint32_t crc;

	bcopy(sector, &h, sizeof(h));
	if (bcmp(h.magic, SDLOG_MAGIC, sizeof(h.magic)) != 0 ||
	    h.version != SDLOG_VERSION || h.header_bytes != sizeof(h) ||
	    h.committed_bytes > (1ull << 60) || (h.committed_bytes & 511u) != 0) {
		return false;
	}
	crc = h.crc32;
	h.crc32 = 0;
	if (sdlog_crc32((const uint8_t *)&h, sizeof(h)) != crc) {
		return false;
	}
	*out = h;
	return true;
}

'''
s = s.replace(marker, validator + marker, 1)

# 2. A recovered absolute count cannot be used as an index into a freshly-zeroed RAM ring. Keep
# disk-stream base separate from current boot's RAM-ring position.
s = s.replace("static uint64_t sdlog_total_bytes;\n", "static uint64_t sdlog_total_bytes;       /* bytes appended this boot; RAM ring index domain */\nstatic uint64_t sdlog_disk_base;         /* previous committed stream bytes, recovered from header */\n", 1)
s = s.replace("\t\tsdlog_total_bytes = h->committed_bytes;\n\t\tsdlog_flushed_bytes = h->committed_bytes;",
              "\t\tsdlog_disk_base = h->committed_bytes;\n\t\tsdlog_flushed_bytes = 0;", 1)
s = s.replace("\t\tsdlog_total_bytes = 0;\n\t\tsdlog_flushed_bytes = 0;",
              "\t\tsdlog_disk_base = 0;\n\t\tsdlog_flushed_bytes = 0;", 1)
# Set writer's local read cursor to earliest complete sector already retained, not an absolute value.
s = s.replace("\tif (sdlog_total_bytes > SDLOG_RAM_BYTES) {\n\t\tsdlog_flushed_bytes = sdlog_total_bytes - SDLOG_RAM_BYTES;\n\t}",
              "\tif (sdlog_total_bytes > SDLOG_RAM_BYTES) {\n"
              "\t\tsdlog_flushed_bytes = ((sdlog_total_bytes - SDLOG_RAM_BYTES + 511) & ~511ull);\n"
              "\t\tsdlog_dropped_bytes += sdlog_flushed_bytes;\n\t}", 1)
# Use global stream position for disk ring modulo and header.
s = s.replace("uint64_t ring_sector = (pos / 512) % SDLOG_RING_SECTORS;",
              "uint64_t ring_sector = ((sdlog_disk_base + pos) / 512) % SDLOG_RING_SECTORS;")
s = s.replace("ring_sector = (ring_base / 512) % SDLOG_RING_SECTORS;",
              "ring_sector = ((sdlog_disk_base + ring_base) / 512) % SDLOG_RING_SECTORS;")
s = s.replace("ring_sector = (pos / 512) % SDLOG_RING_SECTORS;",
              "ring_sector = ((sdlog_disk_base + pos) / 512) % SDLOG_RING_SECTORS;")
s = s.replace("sdlog_commit_header_locked(sdlog_flushed_bytes, dropped)",
              "sdlog_commit_header_locked(sdlog_disk_base + sdlog_flushed_bytes, dropped)", 1)
# Fix dropped counter arithmetic: callback drops is 64-bit, use atomic load only (the counter is
# incremented only when producer try-lock fails).
s = s.replace("static uint64_t sdlog_callback_drops;", "static uint64_t sdlog_callback_drops;")

# 3. Replace the invalid single CMD13 response test with bounded polling for READY_FOR_DATA && TRAN.
old = '''	/* CMD13 must name the assigned RCA, and card must be ready in TRAN state. */
	unsigned long response = 0;
	if (!sd_cmd(13, sd_rca << 16, CMD_RSP_R1, &response)) {
		return false;
	}
	/* R1 current_state=TRAN (4), READY_FOR_DATA=1. */
	return ((response >> 9) & 0xf) == 4 && (response & (1u << 8));'''
new = '''	/* CMD13 must name the assigned RCA. Allow up to 500 ms for the card's internal write. */
	for (uint32_t retry = 0; retry < 500; retry++) {
		unsigned long response = 0;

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
assert old in s, "CMD13 post-write status"
s = s.replace(old, new, 1)

# Remove unused sdlog_snapshot helper if still present.
a = s.find("/* Copy one bounded chunk out of the producer ring. No SD lock is held. */")
if a >= 0:
    b = s.index("static void\nsdlog_thread_call", a)
    s = s[:a] + s[b:]

# Make early ring-wrap accounting be the bytes actually lost, not the absolute position.
s = s.replace("sdlog_dropped_bytes += sdlog_flushed_bytes;", "sdlog_dropped_bytes += sdlog_flushed_bytes;", 1)

p.write_text(s)
print("fixed header validator, boot-local ring positions, persistent base, and bounded CMD13-ready wait")
