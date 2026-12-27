#!/usr/bin/env python3
from pathlib import Path
import sys
p=Path(sys.argv[1]); s=p.read_text()
# At boot, session-base is the ring's absolute producer position. Header offsets are session-local.
s=s.replace('''	sdlog_session_base = (oldest + 511u) & ~511ull;
	sdlog_data_flushed = sdlog_committed_bytes = sdlog_retained_start = sdlog_dropped_bytes = 0;''',
'''\tsdlog_session_base = (oldest + 511u) & ~511ull;
\tsdlog_data_flushed = sdlog_committed_bytes = 0;
\tsdlog_retained_start = 0;
\tsdlog_dropped_bytes = sdlog_session_base;''')
# Don't let complete payload writes overflow into the two tail sectors or the next boot's slot.
s=s.replace('''		uint32_t data_index = (uint32_t)(local_pos / 512u);
		uint64_t lba = SDLOG_LBA_START + SDLOG_HEADER_COPIES +
		    sdlog_session_start_sector + data_index;''',
'''\t\tuint32_t data_index = (uint32_t)(local_pos / 512u);
\t\tif (data_index >= SDLOG_PAYLOAD_SECTORS) {
\t\t\t/* The remaining two sectors belong exclusively to alternating partial-tail records. */
\t\t\tbreak;
\t\t}
\t\tuint64_t lba = SDLOG_LBA_START + SDLOG_HEADER_COPIES +
\t\t    sdlog_session_start_sector + data_index;''')
# Retained start is local-session position, not the producer's absolute ring cursor.
s=s.replace('''			sdlog_retained_start = oldest;''', '''\t\t\tsdlog_retained_start = oldest > sdlog_session_base ? oldest - sdlog_session_base : 0;''')
# Count exact pre-session lost bytes, not an absolute-cursor-sized value.
s=s.replace('''	uint64_t oldest = sdlog_total_bytes > SDLOG_RAM_BYTES ? sdlog_total_bytes - SDLOG_RAM_BYTES : 0;
	sdlog_session_base = (oldest + 511u) & ~511ull;
	sdlog_data_flushed = sdlog_committed_bytes = sdlog_retained_start = sdlog_dropped_bytes = 0;''',
'''\tuint64_t oldest = sdlog_total_bytes > SDLOG_RAM_BYTES ? sdlog_total_bytes - SDLOG_RAM_BYTES : 0;
\tsdlog_session_base = (oldest + 511u) & ~511ull;
\tsdlog_data_flushed = sdlog_committed_bytes = sdlog_retained_start = 0;
\tsdlog_dropped_bytes = sdlog_session_base;''')
p.write_text(s)
print('fixed relative retained/dropped counters and bounded payload to its slot')
