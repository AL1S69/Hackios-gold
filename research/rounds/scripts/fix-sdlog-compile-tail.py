#!/usr/bin/env python3
from pathlib import Path
import sys
p=Path(sys.argv[1]); s=p.read_text()
needle='static uint64_t sdlog_tail_from;'
if needle not in s:
    print('tail marker already absent')
elif 'static uint32_t sdlog_tail_bytes;' not in s:
    s=s.replace(needle,needle+'\nstatic uint32_t sdlog_tail_bytes;',1)
    p.write_text(s)
    print('tail byte counter declaration added')
else:
    print('tail byte counter declaration already present')
