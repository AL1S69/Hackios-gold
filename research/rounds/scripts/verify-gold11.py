import gzip,struct,sys,json,hashlib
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
    return r[:0x40000],r[0x40000:off],entries
src,img=map(Path,sys.argv[1:]); _,old,base=parse(src); loader,android,e=parse(img)
assert android==old and all(e[k]==base[k] for k in ('kernel','flashboot'))
assert e['ramdisk']==img.with_name('root.apfs').read_bytes() and e['ramdisk'][32:36]==b'NXSB'
for marker in (b'loader_return_after', b'_loader_return_timer\0', b'_loader_log_ring_at\0',b'fbscale\0',b'fbtrace\0',b'fbshot\0'):
    assert marker in e['kernel'],marker
for marker in (b'GOLD11 watcher 540s',b'GOLD11 SD 4-bit reference matched',b'GOLD11 SD reidentify 1-bit',b'GOLD11 elapsed s:'):
    assert marker in loader,marker
cmd=loader.split(b'debug=0x8 serial=3 rd=md0 ',1)[1].split(b'\0',1)[0]
assert cmd==b'cpus=7 mali=0 gpu=0 metal=0 gl=1 caenv=GALLIUM_DRIVER=softpipe caenv=LIBGL_ALWAYS_SOFTWARE=1 fbscale=2 fbtrace=8 fbshot=5 fbshot_every=30 touchscreen=4 loader_return_after=510',cmd
assert not any(m in loader for m in (b'sd_root=1',b'emmc_root=1',b'ufs NXSB verified'))
m=json.loads(img.with_suffix('.json').read_text()); assert m['device_written'] is False and m['output_sha256']==hashlib.sha256(img.read_bytes()).hexdigest()
print('GOLD11 checked:',cmd,len(e['ramdisk']),len(img.read_bytes()))
