from pathlib import Path
import struct,hashlib,base64,gzip
w=Path(__file__).resolve().parent
fat=gzip.decompress(base64.b64decode((w/'fat20.gz.b64').read_bytes()));aux=(w/'gold25-root.apfs').read_bytes()
sha=lambda b:hashlib.sha256(b).hexdigest()
assert sha(fat)=='cf32cf238efaaea08eaef3d29ad5f143486ef2bdbc0106adb3b24be1c1f0a4a3' and sha(aux)=='aa2ed9de9e5c5b98d76436b2918480eae88e1854b2b64da2a64dae4326731b17'
assert len(aux)==11504*512 and len(fat)==10368*512
old=bytes.fromhex('002021000cfeffff00080000dfc7a303')+bytes(48)+b'\x55\xaa'
def entry(kind,lo,hi):return struct.pack('<B3sB3sII',0,b'\xfe\xff\xff',kind,b'\xfe\xff\xff',lo,hi-lo)
new=entry(12,2048,41943040)+entry(0xda,41943040,61065216)+bytes(32)+b'\x55\xaa'
assert struct.unpack_from('<I',fat,32)[0]==41943040-2048
assert 46137344+4194304==50331648 and 50331648+4936616<55572480<55574528 and 55574528+11504<58720256
bundle=gzip.compress(fat+aux,compresslevel=6,mtime=0)
s=(w/'deploy.in').read_text();s=s.replace('@OLD@',old.hex()).replace('@NEW@',new.hex()).replace('@ENTRY64@',base64.b64encode(new).decode()).replace('@FAT@',sha(fat)).replace('@AUX@',sha(aux)).replace('@BUNDLEHASH@',sha(bundle)).replace('@LINE@',str(s.count('\n')+1))
assert s.endswith('exit 0\n') and '@' not in s
b=s.encode()+base64.encodebytes(bundle);(w/'gold-ios-deploy.sh').write_bytes(b);print('installer',len(b),sha(b))
