from pathlib import Path
import subprocess as sp,plistlib,hashlib,json,shutil,os
h=Path('/home/builder/hakios');g=h/'gold-hakios';d=g/'ios18-22G100';w=Path('/mnt/d/Gold-iOS18-22G100');p=d/'cryptex-app';assert p.resolve()==p
u=g/'xnu-deps/host/bin/unzbm';src=g/'xnu-deps/build/lzbitmap'
if not u.is_file():
 u=d/'unzbm';sp.run(['cc','-O2','-w','-o',str(u),str(src/'unzbm.c'),str(src/'libzbitmap.c')],check=True)
items=[str(f)[:-len(':com.apple.decmpfs')] for f in p.rglob('*:com.apple.decmpfs') if f.is_file()];print('compressed',len(items),flush=True)
for f in items:
 path=Path(f);assert path.resolve()==path and path.is_relative_to(p) and not path.is_symlink();assert all(not Path(f+s).is_symlink() for s in (':com.apple.decmpfs',':com.apple.ResourceFork'))
for i in range(0,len(items),150):sp.run([str(u),*items[i:i+150]],check=True)
left=list(p.rglob('*:com.apple.*'));print('left',len(left));assert not left and all(Path(f).stat().st_size>0 for f in items)
files=[f for f in p.rglob('*') if f.is_file() and not f.is_symlink()];exe=p/'usr/libexec/webbookmarksd';assert exe.stat().st_size>1000
print('files',len(files),'bytes',sum(f.stat().st_size for f in files),'webbookmarksd',exe.read_bytes()[:12].hex());(d/'.done-cryptex-app').touch()
s=h/'original-mtk-20F66/jb/root/var/jb/Applications/Sileo.app';info=plistlib.loads((s/'Info.plist').read_bytes());assert info['CFBundleIdentifier']=='org.coolstar.SileoStore';a=d/'staged-apps';a.mkdir(exist_ok=True);t=a/s.name
if not t.exists():shutil.copytree(s,t,symlinks=True)
assert (t/info['CFBundleExecutable']).read_bytes()==(s/info['CFBundleExecutable']).read_bytes();print('staged Sileo',info['CFBundleShortVersionString']);(w/'appos-verified.json').write_text(json.dumps({'files':len(files),'bytes':sum(f.stat().st_size for f in files),'compressed_remaining':len(left),'staged_not_installed':str(t)},indent=2))
