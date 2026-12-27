#!/usr/bin/env python3
"""Decode GOLDSD06 boot-session log from raw 16 MiB SD region at LBA 0x3800000."""
import struct, sys, zlib
from pathlib import Path
SECTOR=512; AREA_SECTORS=32768; HEADERS=2
DATA_SECTORS=AREA_SECTORS-HEADERS
RAM_BYTES=1<<20; SESSION_SECTORS=RAM_BYTES//SECTOR
PAYLOAD_SECTORS=SESSION_SECTORS-2; SESSION_COUNT=DATA_SECTORS//SESSION_SECTORS
MAGIC=b'GOLDSD06'; VERSION=6; NO_TAIL=0xffffffff
# Kernel fields: magic/version/header_bytes/boot_id/start/span/committed/retained/dropped/seq/tail_sector/tail_bytes/crc
FMT='<8sIIQIIQQQQIII'; CRC_OFFSET=72

def parse_header(raw,slot):
    if len(raw)!=SECTOR: return None
    (magic,version,hbytes,boot,start,span,committed,retained,dropped,seq,tail_sector,tail_bytes,crc)=struct.unpack_from(FMT,raw)
    if magic!=MAGIC or version!=VERSION or hbytes!=SECTOR: return None
    if span!=SESSION_SECTORS or start+span>DATA_SECTORS: return None
    if retained>committed or committed-retained>RAM_BYTES: return None
    if tail_bytes:
        if tail_bytes>=SECTOR or tail_sector not in (PAYLOAD_SECTORS,PAYLOAD_SECTORS+1): return None
    elif tail_sector!=NO_TAIL: return None
    check=bytearray(raw); struct.pack_into('<I',check,CRC_OFFSET,0)
    if zlib.crc32(check)&0xffffffff != crc: return None
    return dict(slot=slot,boot=boot,start=start,committed=committed,retained=retained,
                dropped=dropped,seq=seq,tail_sector=tail_sector,tail_bytes=tail_bytes)

def decode(raw):
    if len(raw)<AREA_SECTORS*SECTOR: raise ValueError(f'need {AREA_SECTORS*SECTOR} bytes, got {len(raw)}')
    hs=[parse_header(raw[i*SECTOR:(i+1)*SECTOR],i) for i in range(HEADERS)]
    hs=[h for h in hs if h]
    if not hs: raise ValueError('no valid GOLDSD06 header: logger has not committed or wrong LBA/format')
    h=max(hs,key=lambda h:h['seq'])
    if h['committed'] == 0:
        return h,b''  # valid session-start marker; no log bytes are committed yet
    off=(HEADERS+h['start'])*SECTOR
    payload_ring=raw[off:off+PAYLOAD_SECTORS*SECTOR]
    begin,end=h['retained'],h['committed']
    if end-begin>PAYLOAD_SECTORS*SECTOR: raise ValueError('retained range exceeds payload slot')
    suffix=bytearray()
    if h['tail_bytes']:
        tail_from=end-h['tail_bytes']
        if tail_from<begin or tail_from%SECTOR!=0: raise ValueError('invalid tail boundary')
        suffix.extend(payload_ring[n%(PAYLOAD_SECTORS*SECTOR)] for n in range(begin,tail_from))
        tail_off=off+h['tail_sector']*SECTOR
        suffix.extend(raw[tail_off:tail_off+h['tail_bytes']])
    else:
        suffix.extend(payload_ring[n%(PAYLOAD_SECTORS*SECTOR)] for n in range(begin,end))
    return h,bytes(suffix)

def main():
    if len(sys.argv) not in (2,3): raise SystemExit('Usage: read-gold-sdlog.py sdlog-area.bin [OUT.txt]')
    h,data=decode(Path(sys.argv[1]).read_bytes())
    print(f"GOLDSD06 seq={h['seq']} hdr={h['slot']} boot={h['boot']:#x} slot={h['start']} "
          f"range=[{h['retained']},{h['committed']}) dropped={h['dropped']} bytes={len(data)}",file=sys.stderr)
    text=data.decode('utf-8','replace').replace('\r','')
    if len(sys.argv)==3: Path(sys.argv[2]).write_text(text,encoding='utf-8')
    else: sys.stdout.write(text)
if __name__=='__main__': main()
