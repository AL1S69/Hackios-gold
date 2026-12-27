import sys,hashlib,json,plistlib,struct,gzip
from pathlib import Path

def parse(path):
    b=path.read_bytes();assert b[:8]==b'ANDROID!' and len(b)<=0x4000000
    r=gzip.decompress(b[4096:4096+struct.unpack_from('<I',b,8)[0]])
    off=struct.unpack_from('<Q',r,48)[0];assert r[off:off+4]==b'XNUP'
    p=off+8;end=p+struct.unpack_from('<I',r,off+4)[0];entries={};assert end<=len(r)
    while p+24<=end:
        name,n,res=struct.unpack_from('<16sII',r,p); p+=24
        name=name.rstrip(b'\0').decode()
        if not name:break
        assert not res and name not in entries and p+n<=end
        entries[name]=r[p:p+n];p+=(n+15)&~15
    assert p==end and set(entries)=={'kernel','ramdisk','flashboot'}
    return r[:0x40000],r[0x40000:off],entries
old,android,ref=parse(Path(sys.argv[1])); loader,fallback,e=parse(Path('GOLD14.img'))
assert fallback==android and e['kernel']==ref['kernel'] and e['flashboot']==ref['flashboot']
assert e['ramdisk']==Path('root.apfs').read_bytes() and e['ramdisk'][32:36]==b'NXSB'
def args(b):return b.split(b'debug=0x8 serial=3 rd=md0 ',1)[1].split(b'\0',1)[0]
assert args(old)==args(loader) and b'gold_hold=1 gold_wake=1' in args(loader)
for m in (b'GOLD14 SD 4-bit',b'GOLD14 watcher 870s',b'GOLD13 ',b'G14 '):assert m in loader,m
for f in ('bin/nullxpc','bin/cputop','bin/rwtouch','lib/libredwood.dylib','lib/libredwood-sb.dylib'):
    p=Path('root')/f;b=p.read_bytes();assert p.stat().st_mode&0o111 and len(b)>16384
    assert struct.unpack_from('<IIII',b)==(0xfeedfacf,0x100000c,0,2 if f.startswith('bin/') else 6)
    if f.startswith('lib/'):
        assert ('/redwood/'+f).encode() in b and b'kern.redwood.host_keep' in b
        assert (b'idleDisabled' if '-sb' in f else b'HID dispatch') in b
    print(f,len(b))
sk=Path('root/etc/var.skel').read_bytes();assert len(sk)<16384 and sk.endswith(b'\n') and b'\t/private/var/mobile\n' in sk
for line in sk.decode().splitlines():
    a=line.split('\t')
    if a[0]=='f':assert (Path('root')/a[5][1:]).is_file()
assert plistlib.loads(Path('root/var/mobile/Library/Preferences/com.apple.migration.plist').read_bytes())['LastSystemVersion']=='20F66'
assert not [p for p in Path('root/bin').iterdir() if p.stat().st_size==0]
m=json.loads(Path('GOLD14.json').read_text());assert not m['device_written'] and m['output_sha256']==hashlib.sha256(Path('GOLD14.img').read_bytes()).hexdigest()
print('PASS',m['output_sha256'],m['output_bytes'],len(sk))
