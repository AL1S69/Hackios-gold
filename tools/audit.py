#!/usr/bin/env python3
"""Check the actual git index, not the developer's private local/ tree."""
import pathlib, re, subprocess
root=pathlib.Path(__file__).resolve().parents[1]
def git(*args):return subprocess.check_output(['git',*args],cwd=root)
files=git('ls-files','-z').decode().strip('\0').split('\0')
required=['kernel/base.patch','kernel/overlay/bsd/dev/gold_voltage.h','loader/menu.h','userland/gold/ax.m','sd/deploy.in','sd/prepare.sh','.github/workflows/gold.yml','docs/BUGS.md']
missing=set(required)-set(files)
if missing:raise SystemExit('missing '+str(missing))
problems=[]
for f in files:
 p=root/f
 if f.startswith(('local/','out/','work/')) or re.search(r'(?i)(?:\.img|\.apfs|\.ipsw|\.dmg|\.ipa|\.key|\.p12|\.bin|\.dylib|\.dtb|\.dts|\.pem|\.log|\.pyc|\.zip|\.tar|_fw\.h|/touchfw\.h|/identity\.h|ramoops-\d+)$',f):problems.append(f);continue
 if p.is_symlink() or p.stat().st_size>2000000:problems.append(f);continue
 b=p.read_bytes()
 if p.suffix.lower() not in ('.jpg','.png') and (b'\0' in b or re.search(rb'github_pat_[A-Za-z0-9_]{20,}|gh[pousr]_[A-Za-z0-9]{30,}|-----BEGIN (?:RSA |OPENSSH |EC )?PRIVATE KEY-----|AKIA[0-9A-Z]{16}',b)):problems.append(f)
if problems:raise SystemExit('review: '+str(problems))
print('PASS tracked paths and working files:',len(files))
