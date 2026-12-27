#!/usr/bin/env python3
"""Fix scratch-tail safety: keep old committed tail on its sector until a new tail exists."""
from pathlib import Path
import sys
p=Path(sys.argv[1]); s=p.read_text()
s=s.replace('if (sdlog_enabled && (written || tail_bytes || sdlog_committed_bytes != commit_end)) {',
            'if (sdlog_enabled && sdlog_committed_bytes != commit_end) {',1)
p.write_text(s)
