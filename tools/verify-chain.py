#!/usr/bin/env python3
"""Pre-flight check of a chainboot-built image: decompress the kernel blob and
verify the program's arm64 header carries the Android Image length and offset."""
import gzip, struct, sys

p = sys.argv[1]
d = open(p, "rb").read()
hver = struct.unpack_from("<I", d, 40)[0]
page = 4096 if hver in (3, 4) else struct.unpack_from("<I", d, 36)[0]
ksize = struct.unpack_from("<I", d, 8)[0]
kernel = d[page:page + ksize]
blob = gzip.decompress(kernel)
print(f"header v{hver} page={page} kernel_gz={ksize} blob={len(blob)}")
print("program magic:", blob[0x38:0x3c], "image_size@0x10:", hex(struct.unpack_from("<Q", blob, 0x10)[0]))
img_len = struct.unpack_from("<Q", blob, 0x28)[0]
pay_off = struct.unpack_from("<Q", blob, 0x30)[0]
print(f"res2 (Android Image length) = {img_len:#x} ({img_len})")
print(f"res3 (payload offset)       = {pay_off:#x}")
android = blob[0x40000:0x40000 + 16]
print("first bytes of Android Image at 0x40000:", android.hex(), "| magic at +0x38:", blob[0x40000+0x38:0x40000+0x3c])
ok = blob[0x38:0x3c] == b"ARM\x64" and blob[0x40000+0x38:0x40000+0x3c] == b"ARM\x64" and img_len > 0
print("PRE-FLIGHT:", "OK" if ok else "FAILED")
sys.exit(0 if ok else 1)
