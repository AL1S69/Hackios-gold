import gzip, struct, sys, json, hashlib
from pathlib import Path

def parse(path):
    b=path.read_bytes()
    assert b[:8]==b'ANDROID!' and len(b)<=0x4000000
    r=gzip.decompress(b[4096:4096+struct.unpack_from('<I',b,8)[0]])
    off=struct.unpack_from('<Q',r,48)[0]
    assert r[off:off+4]==b'XNUP'
    p=off+8; end=p+struct.unpack_from('<I',r,off+4)[0]; entries={}
    assert end<=len(r)
    while p+24<=end:
        name,n,res=struct.unpack_from('<16sII',r,p); p+=24
        name=name.rstrip(b'\0').decode()
        if not name: break
        assert not res and name not in entries and p+n<=end
        entries[name]=r[p:p+n]; p+=(n+15)&~15
    assert p==end and set(entries)=={'kernel','ramdisk','flashboot'}
    return r[:0x40000], r[0x40000:off], entries
src,img=map(Path,sys.argv[1:]); _,old,base=parse(src); loader,android,e=parse(img)
assert android==old and e==base
assert hashlib.sha256(e['kernel']).hexdigest()=='ec0cd6157515f3299ba924b5f423862da9fb48e33d237040cc7078b1171ad09b'
for marker in (b'loader_return_after', b'_loader_log', b'_loader_stub_slot', b'_loader_return_timer\0', b'_loader_return_timer_init\0', b'___startup_EARLY_BOOT_entry_loader_return_timer_init_', b'_loader_log_ring_at\0', b'_loader_log_wrapped\0'):
    assert marker in e['kernel'], marker
for marker in (b'rd=md0 cpus=7 mali=0 touchscreen=4 loader_return_after=510', b'GOLD10 watcher 540s', b'GOLD10 SD->RAM',b'GOLD10 bad SD APFS header',b'GOLD10 elapsed s:'):
    assert marker in loader, marker
assert not any(m in loader for m in (b'sd_root=1',b'emmc_root=1',b'ufs NXSB verified'))
m=json.loads(img.with_suffix('.json').read_text()); assert m['device_written'] is False and m['output_sha256']==hashlib.sha256(img.read_bytes()).hexdigest()
print('GOLD10: unchanged Android and XNUP payloads; timer and SD RAM markers OK')
