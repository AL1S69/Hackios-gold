from pathlib import Path
import os,sys,plistlib,hashlib,re
W=Path(__file__).resolve().parent;sys.path.insert(0,str(W.parent/'gold38'));import apfs
p=Path('D:/Gold-16-20F66/system-20F66.apfs');assert p.stat().st_size==2527547392
if not hasattr(os,'pread'):
 def pread(fd,n,off):os.lseek(fd,off,0);return os.read(fd,n)
 os.pread=pread
 def init(self,path):self.fd=os.open(path,os.O_RDONLY|os.O_BINARY);self.size=os.lseek(self.fd,0,os.SEEK_END);self.path=path
 apfs.RawImage.__init__=init
c=apfs.Container(str(p));v=apfs.pick_volume(c,None);out={};total=0
for base in ['/System/Library/CoreServices/SpringBoard.app','/System/Library/PrivateFrameworks','/System/Library/ControlCenter/Bundles','/System/Library/Frameworks']:
 x=v.lookup(base)
 if not x:continue
 paths=[base] if base.endswith('.app') else [base+'/'+name for name,_,dt in v.dir_entries(x[0]) if dt==4 and name.startswith(('SpringBoard','ControlCenter','CoverSheet','UIKitCore','MediaControls','SystemUI','BatteryCenter','WiFiKit','Bluetooth','ChatKit','HomeScreen','CCUI','MobileTimer','Connectivity','Focus','DisplayModule','Flashlight','AirPlay','DoNotDisturb','ScreenMirroring','VolumeModule','OrientationLock','BrightnessModule','AirDrop','NowPlaying','MediaRemote'))]
 for path in paths:
  for name,i,t in v.dir_entries(v.lookup(path)[0]):
   if t!=8 or not name.endswith('.loctable'):continue
   q=plistlib.loads(v.inode(i).contents());zh=q.get('zh_CN',{});en=q.get('en',{});
   if not isinstance(zh,dict) or not isinstance(en,dict):continue
   # Only use plain, unformatted entries. Preserve all substitutions and plural handling.
   d={key:value for key,value in zh.items() if isinstance(value,str) and isinstance(en.get(key),str) and value and '%' not in value+en[key] and len(value)<512 and value!=en[key]}
   if d:out.setdefault(path,{})[name[:-9]]=d;total+=len(d)
assert c.blocks.cksum_bad==0 and total>300;print('bundles',len(out),'strings',total,list(out['/System/Library/CoreServices/SpringBoard.app'])[:5]);assert 'SpringBoard' in out['/System/Library/CoreServices/SpringBoard.app'];p.with_name('gold-zh.plist').open('xb').write(plistlib.dumps(out,fmt=plistlib.FMT_BINARY))
