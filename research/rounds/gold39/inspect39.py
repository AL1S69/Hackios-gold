from pathlib import Path
import sys,os,struct,hashlib
W=Path(__file__).resolve().parent;sys.path.insert(0,str(W.parent/'gold38'));import apfs
p=Path('D:/Gold-16-20F66/system-20F66.apfs');assert p.stat().st_size==2527547392
if not hasattr(os,'pread'):
 def pread(fd,n,off):
  os.lseek(fd,off,0);return os.read(fd,n)
 os.pread=pread
 def init(self,path):
  self.fd=os.open(path,os.O_RDONLY|os.O_BINARY);self.size=os.lseek(self.fd,0,os.SEEK_END);self.path=path
 apfs.RawImage.__init__=init
c=apfs.Container(str(p));v=apfs.pick_volume(c,None);print(v.volname,v.num_files,v.num_directories,flush=True)
for n in ['System/Library/CoreServices/SpringBoard.app','System/Library/PrivateFrameworks/SpringBoardHome.framework','System/Library/PrivateFrameworks/SpringBoardUIServices.framework','Applications/Preferences.app','System/Library/Caches/com.apple.dyld','System/Cryptexes/OS/System/Library/Caches/com.apple.dyld','System/Library/Fonts/LanguageSupport','System/Library/PrivateFrameworks/ChronoCore.framework/Support/chronod']:
 x=v.lookup(n);print(n,x,flush=True)
 if not x or x[1]!=4:continue
 ents=list(v.dir_entries(x[0]));print([t[0] for t in ents if t[0].endswith(('lproj','.loctable','.ttc')) or t[0].startswith('dyld_shared_cache')][:12],flush=True)
 for name,i,t in ents:
  if name!='dyld_shared_cache_arm64':continue
  b=v.inode(i).contents();print('cache',len(b),b[:16]);off,num=struct.unpack_from('<II',b,24);print(off,num)
  if not num:off,num=struct.unpack_from('<II',b,0x1c0)
  if 0<num<5000 and 0<off<len(b)-32*num:
   imgs=[]
   for k in range(num):
    addr,_,_,idx,_=struct.unpack_from('<QQQII',b,off+k*32);imgs.append((addr,b[idx:idx+300].split(b'\0')[0].decode('utf8','replace')))
   for pc in [0x194b1458c,0x194b14924,0x1949bd884,0x19497f114,0x19eebf770,0x18db87780,0x1896e1650]:print(hex(pc),max((q for q in imgs if q[0]<=pc),default=None))
print('checksum errors',c.blocks.cksum_bad);c.close()
