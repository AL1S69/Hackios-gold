from pathlib import Path
import subprocess as sp,tempfile,hashlib,struct
w=Path(__file__).resolve().parent
with tempfile.TemporaryDirectory() as tmp:
 t=Path(tmp);d=t/'disk';sys=t/'sys';p=t/'deploy.sh';mount=t/'mounts';mount.write_text('1 2 0:2 / / rw - tmpfs tmpfs rw\n');(t/'swaps').write_text('Filename Type\n')
 for n,v in [('device/type','SD'),('device/cid','a'*32),('dev','179:0'),('size',61067264),('ro',0),('queue/logical_block_size',512),('mmcblk0p1/dev','179:1'),('mmcblk0p1/start',2048),('mmcblk0p1/size',61065183)]:
  f=sys/n;f.parent.mkdir(parents=True,exist_ok=True);f.write_text(str(v))
 with d.open('wb') as f:
  f.truncate(61067264*512);f.seek(446);f.write(bytes.fromhex('002021000cfeffff00080000dfc7a303')+bytes(48)+b'\x55\xaa');f.seek(2048*512+11);f.write(bytes.fromhex('000240c6050200000000f800003f00ff0000080000dfc7a3031d1d0000'));f.seek(2048*512+67);f.write(bytes.fromhex('6fcaec6c'));f.seek(50331648*512+32);f.write(b'NXSB'+struct.pack('<IQ',4096,617077));f.seek(55268264*512-8);f.write(b'KEEPTHIS');f.seek(58720256*512);f.write(b'LOGSTAYS')
 s=(w/'gold-ios-deploy.sh').read_text().replace('/data/local/tmp/gold-ios-deploy.sh',str(p)).replace('/data/local/tmp',tmp).replace('/sys/block/mmcblk0',str(sys)).replace('/dev/block/mmcblk0',str(d)).replace('[ -b ', '[ -f ').replace('$(getprop ro.product.device)','gold').replace('$(getprop ro.board.platform)','mt6833').replace('/proc/1/mountinfo',str(mount)).replace('/proc/self/mountinfo',str(mount)).replace('/proc/swaps',str(t/'swaps')).replace('\nsync\n','\n:\n')
 assert '/dev/block/' not in s and str(d) in s and d.is_file()
 # Only the temporary simulator treats its unprivileged owner as Android root.
 p.write_text(s.replace('$(id -u)', '0'))
 def run(mode,expect):
  r=sp.run(['sh',str(p),mode],capture_output=True,text=True);print(r.stdout[-440:],r.stderr[-160:]);assert expect in r.stdout+r.stderr,(expect,r.returncode)
 run('--check','CHECK ONLY');mount.write_text('1 2 179:1 / /mnt/media_rw/6CEC-CA6F rw\n');run('--apply','still mounted');mount.write_text('1 2 0:2 / / rw\n');run('--apply','DONE.');run('--apply','already present');sp.run(['sfdisk','--verify',str(d)],check=True)
 with d.open('rb') as f:
  f.seek(2048*512);vol=t/'fat';
  with vol.open('wb') as o:o.write(f.read(10368*512));o.truncate((41943040-2048)*512)
  sp.run(['fsck.fat','-n',str(vol)],check=True);f.seek(55268264*512-8);assert f.read(8)==b'KEEPTHIS';f.seek(58720256*512);assert f.read(8)==b'LOGSTAYS';f.seek(55574528*512);assert f.read(11504*512)==(w/'gold25-root.apfs').read_bytes()
 print('PASS sparse SD: mount refusal, both partitions, FAT32, original system tail, logs, auxiliary volume, rerun refusal')
