#!/usr/bin/env python3
from pathlib import Path
import sys
p=Path(sys.argv[1]); s=p.read_text()

# The first rewrite accidentally retained a separate sdlog_card_ready that was never set: that
# makes the periodic worker return forever. The one authoritative state is sd_card_ready, set by
# SD identify after CMD7/ACMD6.
s=s.replace('static bool sdlog_card_ready;\n','')
s=s.replace('if (!sdlog_card_ready || sd_msdc == 0)', 'if (!sd_card_ready || sd_msdc == 0)')
s=s.replace('if (!sdlog_card_ready) {', 'if (!sd_card_ready) {')

# Larger ring increases the early-boot retention window without changing the SD format.
s=s.replace('#define SDLOG_RAM_BYTES        (128u * 1024u)', '#define SDLOG_RAM_BYTES        (1u << 20)')

# Fix wrong disk-sector index in the overrun branch (must include recovered disk base).
s=s.replace('ring_sector = (pos / 512) % SDLOG_RING_SECTORS;',
            'ring_sector = ((sdlog_disk_base + pos) / 512) % SDLOG_RING_SECTORS;')

# The current reader has an unused snapshot helper that copies arbitrary max_bytes into a 512-byte
# sector buffer. Remove it entirely to prevent future use from becoming an overflow.
a=s.find('/* Copy one bounded chunk out of the producer ring. No SD lock is held. */')
if a>=0:
    b=s.index('static void\nsdlog_thread_call',a)
    s=s[:a]+s[b:]

# Drop unused, unmaintained telemetry globals.
s=s.replace('static uint32_t sdlog_io_cursor;\n','')
s=s.replace('static uint64_t sdlog_ns_since;\n','')

p.write_text(s)
print('fixed logger enable gate (shared card-ready), ring=1MiB, persistent ring sector math; removed unsafe dead helper')
