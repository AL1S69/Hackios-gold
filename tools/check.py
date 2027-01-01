#!/usr/bin/env python3
"""Offline GOLD50 release checks. Never opens a device."""
from pathlib import Path
import gzip, hashlib, struct, sys

def need(ok, reason):
    if not ok:
        raise ValueError(reason)

def kernel(blob):
    need(blob[:8] == bytes.fromhex('cffaedfe0c000001'), 'expected Mach-O arm64')
    for key in (b'G24 triangle closed gate=', b'G32 AS cfg=', b'gold32_mode',
                b'G42 queue n=', b'G36 sd0 p2 verified', b'G36 sd0 requests=',
                b'G47 motor node=', b'G47 long press -> PMIF', b'G44 motor #',
                b'G50 battery ADC', b'G15 FT3683G', b'G38 RTC epoch=', b'G42 PCM offered='):
        need(key in blob, 'missing: ' + key.decode())
    for key in (b'GOLDSD06 session', b'G27 SD header slot='):
        need(key not in blob, 'retired SD writer present')
    print('Gold kernel:', hashlib.sha256(blob).hexdigest())

def image(blob):
    need(blob[:8] == b'ANDROID!' and len(blob) <= 64 << 20, 'boot v4 size/header')
    need(struct.unpack_from('<I',blob,40)[0] == 4, 'not v4')
    raw = gzip.decompress(blob[4096:4096+struct.unpack_from('<I',blob,8)[0]])
    length, pos = struct.unpack_from('<QQ',raw,40)
    need(pos == 0x40000 + ((length+15)&~15) and raw[pos:pos+4] == b'XNUP', 'XNUP offset')
    for i in (0,0x40000): need(raw[i+56:i+60] == b'ARMd', 'bad arm64 image')
    need(any(v in raw[:0x40000] for v in (b'GOLD50-SDROOT', b'GOLD51-SDROOT', b'GOLD52-SDROOT', b'GOLD53-SDROOT', b'GOLD54-SDROOT', b'GOLD55-SDROOT', b'GOLD56-SDROOT', b'GOLD57-SDROOT', b'GOLD58-SDROOT', b'GOLD59-SDROOT', b'GOLD60-SDROOT', b'GOLD61-SDROOT', b'GOLD62-SDROOT', b'GOLD63-SDROOT', b'GOLD64-SDROOT', b'GOLD65-SDROOT', b'GOLD66-SDROOT', b'GOLD67-SDROOT')), 'loader version')
    for key in (b'sd_root=1',b'cpus=7 small_cores_after=0',b'loader_return_after=810',b'GOLD19b watcher 870s'):
        need(key in raw[:0x40000], 'missing loader marker '+str(key))
    end = pos+8+struct.unpack_from('<I',raw,pos+4)[0];pos+=8;items={}
    need(end <= len(raw), 'truncated XNUP')
    for name in ('kernel','ramdisk','flashboot',''):
        tag,size,res=struct.unpack_from('<16sII',raw,pos);pos+=24
        need(tag.rstrip(b'\0').decode()==name and not res and pos+size<=end and bool(size)==bool(name),'bad XNUP entry')
        if name: items[name]=raw[pos:pos+size]
        pos+=(size+15)&~15
    need(pos==end and items['ramdisk'][32:36]==b'NXSB','invalid payload')
    kernel(items['kernel']);return items

if __name__=='__main__':
    for arg in sys.argv[1:]:
        p=Path(arg);b=p.read_bytes()
        if b.startswith(b'ANDROID!'):image(b)
        else:kernel(b)
        print('PASS',p.name)
    if len(sys.argv)<2:raise SystemExit('usage: check.py kernel [boot.img]')
