"""Derive verified aligned offsets for the exact plain APFS payload supplied locally."""
from pathlib import Path
import sys,hashlib,zlib
from wifi52 import FILES
root,fw,target=map(Path,sys.argv[1:]);b=root.read_bytes();rows=[]
for name,(_,digest) in FILES.items():
    f=(fw/name).read_bytes()
    if hashlib.sha256(f).hexdigest()!=digest:raise ValueError(name)
    off=b.find(f)
    if off<0 or off%4096 or b.find(f,off+1)>=0:raise ValueError('not unique and contiguous: '+name)
    rows.append('{%du,%du,0x%08xu}'%(off,len(f),zlib.crc32(f)))
target.write_text('static const struct blob57 blobs57[]={'+','.join(rows)+'};\n')
