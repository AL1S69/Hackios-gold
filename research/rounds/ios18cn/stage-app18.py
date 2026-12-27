from pathlib import Path
import subprocess as sp,plistlib,hashlib,json,shutil
h=Path('/home/builder/hakios');g=h/'gold-hakios';d=g/'ios18-22G100';d.mkdir(exist_ok=True);w=Path('/mnt/d/Gold-iOS18-22G100');p=w/'input/cryptex-app.dmg';assert hashlib.sha256(p.read_bytes()).hexdigest()=='5d09eef998f021253676167fbf8f08250d74362170f2866523a60c325416464a'
apps=[]
for f in h.glob('*/jb/root/var/jb/Applications/*.app/Info.plist'):
 info=plistlib.loads(f.read_bytes());apps.append([str(f.parent),info.get('CFBundleIdentifier'),info.get('CFBundleShortVersionString'),info.get('MinimumOSVersion')])
print('local apps',apps,flush=True)
assert not (d/'cryptex-app').exists()
r=sp.run(['7z','x','-y','-ocryptex-app',str(p)],cwd=d,stdout=sp.PIPE,stderr=sp.STDOUT);print(r.stdout.decode(errors='replace')[-1100:]);files=[str(x.relative_to(d)) for x in (d/'cryptex-app').rglob('*') if x.is_file() and not x.is_symlink()];print('files',len(files),files[:6]);(w/'stage-app-result.json').open('x').write(json.dumps(dict(local_apps=apps,code=r.returncode,files=files),indent=2));exit(r.returncode)
