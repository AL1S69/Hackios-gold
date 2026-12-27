from pathlib import Path
import plistlib,hashlib,json
W=Path(__file__).resolve().parent
jobs=Path('root/LaunchDaemons');services={}
for p in jobs.glob('*.plist'):
 q=plistlib.loads(p.read_bytes());services.update({k:p.name for k in q.get('MachServices',{})})
def add(name,exe,user,ports):
 label='com.apple.'+name
 assert not set(ports).intersection(services)
 job=dict(Label=label,ProgramArguments=[exe],UserName=user,RunAtLoad=False,KeepAlive=False,ThrottleInterval=90,StandardErrorPath='/dev/console',MachServices={n:True for n in ports})
 path=jobs/(label+'.plist');path.open('xb').write(plistlib.dumps(job,fmt=plistlib.FMT_BINARY));assert plistlib.loads(path.read_bytes())==job;services.update({k:path.name for k in ports});print('on demand',label,user,len(ports))
add('bluetoothd','/usr/sbin/bluetoothd','mobile',['com.apple.bluetooth.xpc','com.apple.server.bluetooth','com.apple.server.bluetooth.general.xpc','com.apple.server.bluetooth.classic.xpc','com.apple.server.bluetooth.le.att.xpc','com.apple.server.bluetooth.le.pipe.xpc'])
add('wifid','/usr/sbin/wifid','mobile',['com.apple.wifi.manager'])
add('configd','/usr/libexec/configd','root',['com.apple.SystemConfiguration.configd','com.apple.SystemConfiguration.IPConfiguration','com.apple.SystemConfiguration.DNSConfiguration','com.apple.SystemConfiguration.NetworkInformation'])
sk=Path('root/etc/var.skel');s=sk.read_text();assert s.endswith('\n');
for uid,gid,subdir in [(0,0,'preferences/SystemConfiguration'),(501,501,'mobile/Library/Bluetooth')]:
 path='/private/var/'+subdir;assert path not in s and '\t'+path.rsplit('/',1)[0]+'\n' in s;s+='d\t755\t%d\t%d\t%s\n'%(uid,gid,path)
assert len(s)<16384;sk.write_text(s)
# Only compare the local, owned Android firmware to the prior device inventory; no firmware loading.
fw=W.parent/'gold39/vendor';manifest={}
for p in sorted(fw.glob('*.bin')):manifest[p.name]=[p.stat().st_size,hashlib.sha256(p.read_bytes()).hexdigest()]
assert len(manifest)==9 and 'sipa.bin' in manifest
Path('firmware-local.json').write_text(json.dumps(manifest,indent=2))
