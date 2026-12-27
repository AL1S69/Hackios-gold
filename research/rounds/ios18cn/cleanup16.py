from pathlib import Path
import os,subprocess as sp,shutil,hashlib,json,re
H=Path('/home/builder/hakios');W=Path(__file__).resolve().parent
assert H.resolve(strict=True)==H and shutil.rmtree.avoids_symlink_attacks
G=H/'gold-hakios';O=H/'original-mtk-20F66';M=H/'xnu-kernel-mtk-helio-main'
assert not set(sp.check_output(['ps','-eo','comm='],text=True).split()).intersection({'clang','clang-21','make','ninja','ld.lld','ipsw'})
def digest(p):return hashlib.sha256(p.read_bytes()).hexdigest()
roots=[G,O,M,H/'ref/SLNeko-XNU',H/'hakios-orig',H/'YukinoXNU'];scripts={}
for base in roots:
 for sub in ['.','ios165','userland','userland/src','tools','tools/apfs','bootchain']:
  d=base/sub
  if d.is_dir():
   for p in d.iterdir():
    if p.is_file() and p.suffix in ('.sh','.py','.pl','.rb','.mk','.bash'):scripts[p]=digest(p)
assert all(p in scripts for p in [G/'ios165/fetch.sh',G/'userland/build.sh',O/'userland/build.sh',O/'ios165/fetch.sh'])
# Only known, generated iOS 16 payloads. Never unlink repository scripts or traverse mounts.
allowed=[]
for base in (G,O):
 for n in ['20F66__iPhone10,3_6','rootfs','cryptex','cryptex-app','__pycache__']:allowed.append(base/'ios165'/n)
 for n in ['root','obj','bootroot','bootroot-stage0','system.apfs','root.apfs','boot.apfs','boot-stage0.apfs']:allowed.append(base/'userland'/n)
for n in ['root-mini','root-mini.apfs','obj']:allowed.append(M/'userland'/n)
for n in '''gold31.lqXCSpel gold34pack.HMhx41fR gold35pack.BQR2ZHG8 gold24pack.xGOrt50U gold26pack.XeYPXMGr gold14.6KuHoBZo gold15.KMz0REmT gold25pack.CgMu7bXN gold33.k8HKgSaU gold14.0S19IERW gold32.Foln3T1r gold12.tLPmrvO0 gold27pack.u85qired gold27final.q2bPp7W0 gold11b.qfZ4FCBK gold28.DGWkGnLJ gold19.DyqhuC0H gold24pack.io4zdcT3 gold23pack.Iprhi3wp gold27final.8kj7xPkL gold23pack.PKmUvms2 gold29pack.h1jn31Rz'''.split():allowed.append(G/n/'root')
for p in G.glob('gold*.*'):
 if re.fullmatch(r'gold(?:1[0-9]|2[0-9]|3[0-6])[a-z]*\.[a-zA-Z0-9_]+',p.name):allowed.append(p/'root.apfs')
paths=[]
for p in allowed:
 if not p.exists():continue
 assert p.resolve(strict=True)==p and p.is_relative_to(H) and not p.is_symlink() and not p.is_mount(),p
 assert all(p not in f.parents and p!=f for f in scripts)
 if p.is_dir():
  assert not (p/'.git').exists() and not (p/'build.sh').exists(),p
  if p.name.startswith('20F66'):assert (p/'dyld_shared_cache_arm64.01').is_file()
  if p.name in ('root','root-mini','bootroot','bootroot-stage0','obj'):
   assert not any((p/q).exists() for q in ('src','Makefile','fetch.sh','tools/build.sh')),p
   for q in p.rglob('*'):
    assert q.is_symlink() or not (q.name in ('build.sh','fetch.sh','Makefile') or q.suffix in ('.sh','.py','.bash','.pl','.mk','.rb')),q
 else:
  assert p.suffix=='.apfs' and p.is_file(),p
  with p.open('rb') as f:assert f.read(36)[32:]==b'NXSB',p
 paths.append(p)
log=W/'cleanup16-log.jsonl';start=shutil.disk_usage(H).free
with log.open('a',encoding='utf8') as out:
 for p in paths:
  assert p.resolve(strict=True)==p and p in allowed and p.is_relative_to(H) and not p.is_mount()
  if p.is_dir():shutil.rmtree(p)
  else:p.unlink()
  out.write(json.dumps({'removed':str(p)})+'\n');out.flush()
  if 'ios165' in p.parts or p.name=='system.apfs':print('removed',p,flush=True)
 os.sync();assert all(p.is_file() and digest(p)==v for p,v in scripts.items());assert all(not p.exists() for p in paths)
 result={'paths':len(paths),'verified_scripts':len(scripts),'reclaimed':shutil.disk_usage(H).free-start};print(result,flush=True);out.write(json.dumps(result)+'\n')
print('mounts',sp.check_output(['findmnt','-n','-o','SOURCE,FSTYPE','/'],text=True));sp.run(['fstrim','-v','/'],check=True)
