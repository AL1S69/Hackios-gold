#!/usr/bin/env python3
"""Synthetic tests for the GOLDSD06 SD logger decoder."""
import importlib.util, struct, zlib
from pathlib import Path
SCRIPT=Path(__file__).with_name('read-gold-sdlog.py')
spec=importlib.util.spec_from_file_location('goldlog',SCRIPT)
mod=importlib.util.module_from_spec(spec); spec.loader.exec_module(mod)
img=bytearray(mod.AREA_SECTORS*mod.SECTOR)

def put_header(header_slot, seq, start, payload, tail=b'', dropped=0):
    hdr=bytearray(mod.SECTOR)
    tail_sector=mod.PAYLOAD_SECTORS if tail else mod.NO_TAIL
    struct.pack_into(mod.FMT,hdr,0,mod.MAGIC,mod.VERSION,mod.SECTOR,0xabc000+seq,
        start,mod.SESSION_SECTORS,len(payload)+len(tail),0,dropped,seq,tail_sector,len(tail),0)
    struct.pack_into('<I',hdr,mod.CRC_OFFSET,zlib.crc32(hdr)&0xffffffff)
    img[header_slot*mod.SECTOR:(header_slot+1)*mod.SECTOR]=hdr
    ringbase=(mod.HEADERS+start)*mod.SECTOR
    for i,b in enumerate(payload): img[ringbase+i]=b
    if tail:
        tailbase=ringbase+tail_sector*mod.SECTOR
        img[tailbase:tailbase+len(tail)]=tail

old=b'older committed boot\n'
new=b'new boot: start\n' + b'x' * 496
tail=b'partial tail'
put_header(0,41,0,old)
put_header(1,42,mod.SESSION_SECTORS,new,tail,dropped=7)
h,payload=mod.decode(bytes(img))
assert h['seq']==42 and payload==new+tail,(h,payload)
# A torn newest header must recover previous complete log.
img[mod.SECTOR+mod.CRC_OFFSET]^=0x80
h,payload=mod.decode(bytes(img))
assert h['seq']==41 and payload==old,(h,payload)
# Empty, valid boot-start marker is valid data state, not a corrupt/raw dump.
img[:]=bytes(len(img))
put_header(0,50,4096,b'')
h,payload=mod.decode(bytes(img))
assert h['seq']==50 and payload==b'', (h,payload)
# No valid header must be rejected.
img[0]=0; img[mod.SECTOR]=0
try: mod.decode(bytes(img))
except ValueError: pass
else: raise AssertionError('accepted invalid header')
print('GOLDSD06 parser PASS: newest header, exact partial-tail recovery, torn-header fallback, invalid-area reject')
