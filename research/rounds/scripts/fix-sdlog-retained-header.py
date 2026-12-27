#!/usr/bin/env python3
from pathlib import Path
import sys
p=Path(sys.argv[1]); s=p.read_text()
old='h->retained_start = committed > SDLOG_RAM_BYTES ? committed - SDLOG_RAM_BYTES : 0;'
new='h->retained_start = sdlog_retained_start;'
assert s.count(old)==1, 'expected retained_start formula once'
s=s.replace(old,new,1); p.write_text(s)
print('header now records actual current-session retained start')
