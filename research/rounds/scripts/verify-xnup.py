#!/usr/bin/env python3
"""Verify XNUP entries and system extent table in a packed Android boot image."""
import gzip,struct,sys
from pathlib import Path
img=Path(sys.argv[1]).read_bytes()
page=struct.unpack_from('<I',img,36)[0] or 4096
ks=struct.unpack_from('<I',img,8)[0]
raw=gzip.decompress(img[page:page+ks])
pos=raw.find(b'XNUP')
if pos<0: raise SystemExit('XNUP not found')
magic,size=struct.unpack_from('<II',raw,pos)
if magic!=0x50554e58: raise SystemExit('bad XNUP magic')
p=pos+8; end=p+size; entries={}
while p+24<=end:
 name=raw[p:p+16].split(b'\0')[0]
 if not name: break
 n,res=struct.unpack_from('<II',raw,p+16)
 data=raw[p+24:p+24+n]
 if len(data)!=n: raise SystemExit(f'truncated entry {name!r}')
 entries[name.decode()]=data
 p+=24+((n+15)&~15)
print('XNUP entries:',{k:len(v) for k,v in entries.items()})
if 'ufs' not in entries: raise SystemExit('missing ufs run table')
t=entries['ufs']
count=struct.unpack_from('<I',t)[0]
if len(t)!=8+count*16: raise SystemExit(f'run table length mismatch: count={count} size={len(t)}')
runs=[struct.unpack_from('<QQ',t,8+i*16) for i in range(count)]
print('runs:',count,'bytes:',sum(n for _,n in runs),'first:',runs[0],'last:',runs[-1])
expected=int(sys.argv[2]) if len(sys.argv)>2 else None
if expected is not None and sum(n for _,n in runs)!=expected: raise SystemExit('extent bytes != expected file size')
