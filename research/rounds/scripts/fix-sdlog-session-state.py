#!/usr/bin/env python3
from pathlib import Path
import sys
p=Path(sys.argv[1]); s=p.read_text()
old='''	sdlog_session_base = (oldest + 511u) & ~511ull;
	sdlog_data_flushed = sdlog_committed_bytes = 0;
	sdlog_retained_start = sdlog_dropped_bytes = sdlog_session_base;'''
new='''	sdlog_session_base = (oldest + 511u) & ~511ull;
	/* Session-local counters; the worker's read cursor is absolute in the producer ring. */
	sdlog_data_flushed = sdlog_session_base;
	sdlog_committed_bytes = 0;
	sdlog_retained_start = 0;
	sdlog_dropped_bytes = sdlog_session_base; /* bytes overwritten before logger startup */'''
assert old in s, 'session begin assignment changed; inspect before editing'
s=s.replace(old,new,1)
p.write_text(s)
print('session state now starts with an absolute producer cursor and local committed byte count')
