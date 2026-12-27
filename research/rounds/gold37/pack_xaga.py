#!/usr/bin/env python3
"""Repack the H53/H71 xaga 8-core boot image without touching a device.

The verified H53/H71 images have three layers:

  outer Android boot v4 image (H14 header/ramdisk/signature)
    gzip(loader Image + original Android Image + XNUP(kernel, ramdisk, flashboot))
      loader: mtkloader, a Linux arm64 Image at offset 0
      Android Image: the original boot_a kernel at 0x40000, kept as the fallback
      XNUP: the XNU Mach-O kernel, the APFS data image, and flashboot.apfs

This reads only local files.  It never invokes fastboot, adb or mtkclient.
Given the same inputs it produces the same bytes as H53/H71; see manifests/.
"""
from __future__ import annotations

import argparse
import gzip
import hashlib
import json
from pathlib import Path
import struct

PAGE = 4096
PARTITION_SIZE = 64 << 20
CHAIN_OFFSET = 0x40000
IMAGE_MAGIC = b"ARM\x64"
XNUP_MAGIC = b"XNUP"


def align(n: int, boundary: int) -> int:
    return (n + boundary - 1) & ~(boundary - 1)


def sha256(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def file_sha256(path: Path) -> str:
    return sha256(path.read_bytes())


def parse_android_v4(image: bytes) -> dict:
    """Split the xaga Android boot v4 image; all offsets come from its header."""
    if len(image) < PAGE or image[:8] != b"ANDROID!":
        raise ValueError("not an Android boot image")
    header_version = struct.unpack_from("<I", image, 40)[0]
    header_size = struct.unpack_from("<I", image, 20)[0]
    if header_version != 4 or header_size != 1584:
        raise ValueError(f"want Android boot v4 / 1584-byte header, got v{header_version}/{header_size}")
    kernel_size = struct.unpack_from("<I", image, 8)[0]
    ramdisk_size = struct.unpack_from("<I", image, 12)[0]
    signature_size = struct.unpack_from("<I", image, 1580)[0]
    ramdisk_at = PAGE + align(kernel_size, PAGE)
    signature_at = ramdisk_at + align(ramdisk_size, PAGE)
    end = signature_at + align(signature_size, PAGE)
    if not kernel_size or not ramdisk_size or end > len(image):
        raise ValueError("truncated Android kernel/ramdisk/signature")
    return {
        "header": image[:PAGE],
        "kernel": image[PAGE:PAGE + kernel_size],
        "ramdisk": image[ramdisk_at:ramdisk_at + ramdisk_size],
        "signature": image[signature_at:signature_at + signature_size],
    }


def split_android(image: bytes) -> dict:
    return parse_android_v4(image)


def assemble_android(parts: dict, packed_kernel: bytes) -> bytes:
    header = bytearray(parts["header"])
    struct.pack_into("<I", header, 8, len(packed_kernel))
    out = bytearray(header)
    for data in (packed_kernel, parts["ramdisk"], parts["signature"]):
        out += data
        out += bytes(align(len(data), PAGE) - len(data))
    if len(out) > PARTITION_SIZE:
        raise ValueError(f"image is {len(out)} bytes; boot_a is {PARTITION_SIZE} bytes")
    return bytes(out)


def android_kernel_image(android_boot: bytes) -> bytes:
    """The Android Image that mtkloader keeps at CHAIN_OFFSET as the fallback."""
    kernel = parse_android_v4(android_boot)["kernel"]
    if kernel[:2] == b"\x1f\x8b":
        image = gzip.decompress(kernel)
    else:
        image = kernel
    if image[0x38:0x3c] != IMAGE_MAGIC:
        raise ValueError("Android fallback is not an arm64 Image")
    return image


def encode_xnup(entries: list[tuple[str, bytes]]) -> bytes:
    body = bytearray()
    names = set()
    for name, data in entries:
        if not name or len(name.encode("ascii")) > 15 or name in names:
            raise ValueError(f"bad/duplicate XNUP entry {name!r}")
        names.add(name)
        body += struct.pack("<16sII", name.encode("ascii"), len(data), 0)
        body += data
        body += bytes(align(len(data), 16) - len(data))
    body += bytes(24)
    return XNUP_MAGIC + struct.pack("<I", len(body)) + body


def build_prefix(loader: bytes, android_image: bytes) -> bytes:
    """loader + Android Image + XNUP alignment; preserve the loader's own header hint."""
    if len(loader) > CHAIN_OFFSET:
        raise ValueError(f"loader is {len(loader)} bytes, larger than CHAIN_OFFSET")
    if len(loader) < 0x40 or loader[0x38:0x3c] != IMAGE_MAGIC:
        raise ValueError("loader is not an arm64 Image")
    out = bytearray(loader)
    out += bytes(CHAIN_OFFSET - len(out))
    out += android_image
    payload_offset = align(len(out), 16)
    out += bytes(payload_offset - len(out))
    # res2 is the Android Image length; res3 is the XNUP offset.  image_size at 0x10 is
    # deliberately left as the loader recorded it: H53/H71 keep 0x04400000 there.
    struct.pack_into("<Q", out, 0x28, len(android_image))
    struct.pack_into("<Q", out, 0x30, payload_offset)
    if struct.unpack_from("<Q", out, 0x30)[0] != payload_offset:
        raise ValueError("payload header write failed")
    return bytes(out)


def build_image(base: bytes, android_boot: bytes, loader: bytes,
                kernel: bytes, ramdisk: bytes, flashboot: bytes,
                ufs_runs: bytes | None = None) -> tuple[bytes, dict]:
    base_parts = split_android(base)
    android_image = android_kernel_image(android_boot)
    prefix = build_prefix(loader, android_image)
    entries = [
        ("kernel", kernel),
        ("ramdisk", ramdisk),
        ("flashboot", flashboot),
    ]
    if ufs_runs is not None:
        # where the system image lives on the flash: u32 count, then count x {u64, u64}
        entries.append(("ufs", ufs_runs))
    payload = encode_xnup(entries)
    inner = prefix + payload
    # The verified H53/H71 Image also pads the XNUP body to 16 bytes before gzip.
    inner += bytes(align(len(inner), 16) - len(inner))
    packed = gzip.compress(inner, compresslevel=9, mtime=0)
    image = assemble_android(base_parts, packed)
    return image, {
        "prefix_bytes": len(prefix),
        "android_image_bytes": len(android_image),
        "payload_offset": len(prefix),
        "inner_bytes": len(inner),
        "packed_kernel_bytes": len(packed),
        "outer_ramdisk_bytes": len(base_parts["ramdisk"]),
        "outer_signature_bytes": len(base_parts["signature"]),
    }


def main() -> int:
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--base", type=Path, required=True,
                   help="H14 Android boot image: outer header/ramdisk/signature")
    p.add_argument("--android", type=Path, required=True,
                   help="original xaga boot_a backup: Android fallback Image")
    p.add_argument("--loader", type=Path, required=True,
                   help="mtkloader-h53.bin (the loader Image region)")
    p.add_argument("--kernel", type=Path, required=True, help="XNU Mach-O kernel")
    p.add_argument("--ramdisk", type=Path, required=True, help="root APFS (XNUP ramdisk)")
    p.add_argument("--flashboot", type=Path, required=True, help="flashboot APFS")
    p.add_argument("--ufs-runs", type=Path,
                   help="run table of the system image on the flash (read by the loader)")
    p.add_argument("--out", type=Path, required=True, help="output boot_a image")
    p.add_argument("--manifest", type=Path, help="optional JSON record")
    p.add_argument("--expected-sha256", help="require the output to have this hash")
    p.add_argument("--force", action="store_true", help="overwrite an existing output/manifest")
    args = p.parse_args()

    outputs = [args.out] + ([args.manifest] if args.manifest else [])
    existing = [str(x) for x in outputs if x.exists()]
    if existing and not args.force:
        p.error("refusing to overwrite: " + ", ".join(existing))
    if args.out.exists() and not args.force:
        p.error(f"{args.out} already exists")

    inputs = {
        "base": args.base,
        "android": args.android,
        "loader": args.loader,
        "kernel": args.kernel,
        "ramdisk": args.ramdisk,
        "flashboot": args.flashboot,
    }
    if args.ufs_runs:
        inputs["ufs_runs"] = args.ufs_runs
    ufs_runs = args.ufs_runs.read_bytes() if args.ufs_runs else None
    image, detail = build_image(
        args.base.read_bytes(), args.android.read_bytes(), args.loader.read_bytes(),
        args.kernel.read_bytes(), args.ramdisk.read_bytes(), args.flashboot.read_bytes(),
        ufs_runs)
    digest = sha256(image)
    if args.expected_sha256 and digest != args.expected_sha256:
        raise SystemExit(f"output SHA-256 {digest} != expected {args.expected_sha256}")

    args.out.parent.mkdir(parents=True, exist_ok=True)
    args.out.write_bytes(image)
    record = {
        "output": str(args.out),
        "output_bytes": len(image),
        "output_sha256": digest,
        "boot_partition": "boot_a",
        "device_written": False,
        "inputs": {name: {"path": str(path), "bytes": path.stat().st_size,
                          "sha256": file_sha256(path)} for name, path in inputs.items()},
        "layout": detail,
        "notes": [
            "Only local files are read or written.",
            "The loader Image is preserved byte for byte; the original Android fallback remains at 0x40000.",
            "flashboot is kept as its own XNUP entry; it is not the outer Android ramdisk.",
        ],
    }
    if args.manifest:
        args.manifest.parent.mkdir(parents=True, exist_ok=True)
        args.manifest.write_text(json.dumps(record, indent=2) + "\n")
    print(json.dumps(record, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
