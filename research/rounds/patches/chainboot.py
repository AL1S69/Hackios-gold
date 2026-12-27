#!/usr/bin/env python3
"""
Put a bare-metal program in front of Android's kernel in a boot image.

  chainboot.py <android-boot.img> <program.bin> <out.img> [payload.bin]

LK decompresses the kernel to the load address and enters it there. The new kernel is gzip of:
program.bin, padded to CHAIN_OFFSET, then Android's own (uncompressed) Image. The program runs
first and then moves the Image down to the load address and starts it (mtkloader/fbdiag.c). An
optional payload (mtkloader's "XNUP") follows the Image, 16-aligned. The program's own arm64
header gets the Image's length in res2 (0x28), the payload's offset in res3 (0x30) and a covering
image_size. Everything else - cmdline, ramdisk, signature - is copied from the Android image.

This copy understands header v2 (page size in the header, ramdisk inline) as well as the GKI
header v3/v4 that devices with a separate vendor_boot use (page size 4096, optional boot
signature after the ramdisk).
"""
import gzip
import hashlib
import struct
import sys

CHAIN_OFFSET = 0x40000
BOOT_PARTITION = 64 << 20   # boot_a on the Redmi Note 13 5G (131072 sectors of 512 bytes)


def pad(b, n):
    return b + b'\0' * (-len(b) % n)


def main():
    src, prog_path, out = sys.argv[1:4]
    payload = open(sys.argv[4], 'rb').read() if len(sys.argv) > 4 else b''
    d = open(src, 'rb').read()
    assert d[:8] == b'ANDROID!', 'not an Android boot image'

    hver = struct.unpack_from('<I', d, 40)[0]
    signature = b''
    if hver == 2:
        ksize, _, rsize, _, ssize, _, _, page, _ = struct.unpack_from('<9I', d, 8)
        off = page
        kernel = d[off:off + ksize]; off += (ksize + page - 1) // page * page
        ramdisk = d[off:off + rsize]; off += (rsize + page - 1) // page * page
        second = d[off:off + ssize]; off += (ssize + page - 1) // page * page
        hdr = bytearray(d[:page])
        hdr_size_field = 1632            # recovery_dtbo_size; unused by the writer below
    elif hver in (3, 4):
        page = 4096
        ksize, rsize = struct.unpack_from('<2I', d, 8)
        off = page
        kernel = d[off:off + ksize]; off += (ksize + page - 1) // page * page
        ramdisk = d[off:off + rsize]; off += (rsize + page - 1) // page * page
        if hver == 4:
            sig_size = struct.unpack_from('<I', d, 1580)[0]
            signature = d[off:off + sig_size]
        second = b''
        hdr = bytearray(d[:page])
        hdr_size_field = None
    else:
        raise SystemExit(f'header v{hver}: not supported')

    image = gzip.decompress(kernel) if kernel[:2] == b'\x1f\x8b' else kernel
    assert image[0x38:0x3c] == b'ARM\x64', 'Android kernel is not an arm64 Image'
    linux_image_size = struct.unpack_from('<Q', image, 0x10)[0]

    prog = bytearray(open(prog_path, 'rb').read())
    assert prog[0x38:0x3c] == b'ARM\x64', 'program has no arm64 header'
    assert len(prog) <= CHAIN_OFFSET, 'program too large'
    payload_off = CHAIN_OFFSET + len(pad(image, 16)) if payload else 0
    total = max(CHAIN_OFFSET + linux_image_size, payload_off + len(payload))
    struct.pack_into('<Q', prog, 0x10, (total + 0xfffff) & ~0xfffff)
    struct.pack_into('<Q', prog, 0x28, len(image))
    struct.pack_into('<Q', prog, 0x30, payload_off)
    blob = bytes(prog) + b'\0' * (CHAIN_OFFSET - len(prog)) + image
    if payload:
        blob = pad(blob, 16) + payload
    new_kernel = gzip.compress(blob, 9, mtime=0)

    if hver == 2:
        struct.pack_into('<I', hdr, 8, len(new_kernel))
        sha = hashlib.sha1()
        for part in (new_kernel, ramdisk, second):
            sha.update(part)
            sha.update(struct.pack('<I', len(part)))
        hdr[576:608] = pad(sha.digest(), 32)
        img = (bytes(hdr) + pad(new_kernel, page) + pad(ramdisk, page)
               + pad(second, page))
    else:
        struct.pack_into('<I', hdr, 8, len(new_kernel))
        img = bytes(hdr) + pad(new_kernel, page) + pad(ramdisk, page)
        if hver == 4 and signature:
            img += pad(signature, page)

    if len(img) > BOOT_PARTITION:
        raise SystemExit(f'{out}: {len(img)} bytes, more than the {BOOT_PARTITION} of the boot partition '
                         f'({len(img) - BOOT_PARTITION} too many): the payload has to shrink')
    open(out, 'wb').write(img)
    print(f'{out}: {len(img)} bytes (v{hver}, program {len(prog)}, Image {len(image)}, '
          f'payload {len(payload)}, kernel gz {len(new_kernel)})')


if __name__ == '__main__':
    main()
