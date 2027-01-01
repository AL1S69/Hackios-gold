"""Stage only locally supplied MT6631 soc2_2 E1 images, never generate or flash firmware."""
import hashlib,sys,struct
from pathlib import Path
FILES={
'soc2_2_ram_mcu_1_1_hdr.bin':(0xf0000000,'e705592fc939a24d992f6df78dac01c58fdc845c1ce27a29d546276c03ab1082'),
'soc2_2_ram_wifi_1_1_hdr.bin':(0xf02a0000,'6f88a624813deb4b1b008885f936c6e06cba87397cfd5238e83251081a2d5589'),
'WIFI_RAM_CODE_soc2_2_1_1.bin':(None,'4c090659dd886b27783e0ac1f52ad2463db89583fc8588c88cab9b96407ee8df'),
'soc2_2_ram_bt_1_1_hdr.bin':(0xf0170000,'719bfa45739f6a4502fa2b991e637e39312d6fefb7f8ed1ae21b1d50348a733a')}
def stage(src,dest):
    verified={}
    for name,(addr,digest) in FILES.items():
        data=(src/name).read_bytes()
        if hashlib.sha256(data).hexdigest()!=digest:raise ValueError('wrong firmware revision: '+name)
        if addr is not None:
            if data[16:20]!=b'ALPS' or struct.unpack_from('<I',data,24)[0]&0xffffff00!=addr:raise ValueError('WMT address')
            # Header flags in low byte are not an AP address. Keep original header intact.
            if not 48<len(data)<48+(0x88000 if not addr&0xffffff else 0x160000):raise ValueError('EMI window')
        elif b'PALMER_SOC2_2_E1_MT6631_ASIC' not in data:raise ValueError('wrong A-die')
        verified[name]=data
    dest.mkdir(parents=True,exist_ok=True)
    for name,data in verified.items():
        with (dest/name).open('xb') as f:f.write(data)
        print('MT6631 staged',name,len(data))
if __name__=='__main__':stage(Path(sys.argv[1]),Path(sys.argv[2]))
