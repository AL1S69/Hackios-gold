import os,sys,plistlib,hashlib,subprocess as sp
from pathlib import Path
G=Path('/home/builder/hakios/gold-hakios');tools=G/'tools/apfs';sys.path.insert(0,str(tools));import apfs
root=Path('root');root.mkdir();
def snapshot(img,extract=False):
 c=apfs.Container(str(img));v=apfs.pick_volume(c,None);table={}
 for n,_,fid,t in apfs.walk(v,apfs.ROOT_DIR_INO_NUM):
  obj=v.inode(fid);rel=n[1:];assert not Path(rel).is_absolute() and '..' not in Path(rel).parts
  dest=root/rel;assert dest.parent.resolve().is_relative_to(root.resolve())
  data=b'' if t==4 else obj.contents();table[rel]=(t,obj.owner,obj.group,obj.mode,hashlib.sha256(data).hexdigest())
  if extract:
   if t==4:dest.mkdir()
   elif t==8:dest.open('xb').write(data)
   elif t==10:dest.symlink_to(os.fsdecode(data))
   else:raise ValueError(n)
   if t!=10:dest.chmod(obj.mode&0o7777)
 assert c.blocks.cksum_bad==0;c.close();return table
before=snapshot('ramdisk.apfs',True);sk=root/'etc/var.skel';v=sk.read_text();assert v.endswith('\n') and 'Asia/Shanghai' in v and '.GlobalPreferences.plist' not in v
rel='var/mobile/Library/Preferences/.GlobalPreferences.plist';plist={'AppleLanguages':['zh-Hans-CN','en-US'],'AppleLocale':'zh_CN','AppleMetricUnits':True,'AppleMeasurementUnits':'Centimeters','AppleTemperatureUnit':'Celsius','AppleICUForce24HourTime':True};(root/rel).open('xb').write(plistlib.dumps(plist,fmt=plistlib.FMT_BINARY));sk.write_text(v+'f\t644\t501\t501\t/private/'+rel+'\t/'+rel+'\n');assert sk.stat().st_size<16384
sp.run(['python3',str(tools/'mkapfs.py'),'-z','--plain','fw','-o','root38.apfs','redwood=root'],check=True)
after=snapshot('root38.apfs');changes=[k for k in before if after.get(k)!=before[k]];assert changes==['etc/var.skel'],changes;assert set(after)-set(before)=={rel};assert after[rel][-1]==hashlib.sha256((root/rel).read_bytes()).hexdigest();assert after['etc/var.skel'][-1]==hashlib.sha256(sk.read_bytes()).hexdigest();print('PASS all original APFS entries except var.skel unchanged; zh_CN verified',len(after))
