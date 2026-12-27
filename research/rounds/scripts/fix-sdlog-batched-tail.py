#!/usr/bin/env python3
from pathlib import Path
import sys
p=Path(sys.argv[1]); s=p.read_text()
# Use the already-declared full_end_local for the commit boundary and remove its duplicate declaration.
old='\tuint64_t full_end_local = sdlog_data_flushed - sdlog_session_base;\n\tuint64_t commit_end = full_end_local + tail_bytes;'
new='\tuint64_t commit_end = full_end_local + tail_bytes;'
assert old in s, 'duplicate full_end_local not found'
s=s.replace(old,new,1)
p.write_text(s)
print('removed duplicate full_end_local')
