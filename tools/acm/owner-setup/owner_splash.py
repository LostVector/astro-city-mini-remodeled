"""Build an owner-specific NANDC splash image into a new PC directory."""
import argparse
import gzip
import hashlib
import json
import runpy
import zlib
from pathlib import Path

from owner_payload import OWNER_C, OWNER_SPLASH_C, production_ramdisk
from setup_image import ROOT, acmimg, kit_installer

FACTORY_C = "173845795aab12589c8c0b3c5249809487fc1026a7f113fcc005db5b70026ddd"
FACTORY_KERNEL = "2a5760acee3cb8d0d4d294aab522fd59d8cd19de74313ddb5f7c6e14c3df9b41"
FACTORY_ART = "c07d02e1252982d8cd79dacad061428e1d79d10acf068f0c0e196f1a2708de8c"
KIT_KERNEL = "13286c3651b26ea2baad885ad7e6f56d748f117e8bb4aeee35556256c3f3dc60"
KIT_ART = "bd58395d14d8b8d53fd274c60246b01bd16f445bc9c6948e2d362f3b54e87466"
PRODUCTION_B = "b5700e2924a09cf59dc1d46055523807b8aeefacc39df6ee205a9f7d9c08a6bf"
OWNER_STATUS = "f986ba48397fa5c3fef750241d450a56438d4d79d491ed6c759fae12f8972620"
FACTORY_GZIP = 0x3DFF - 64
KIT_GZIP = 0x3E8B - 64
FACTORY_FRAME = 0x67ADC8
KIT_FRAME = 0x562A18
ROW = 480 * 4
FRAME = 800 * ROW


def digest(data):
    return hashlib.sha256(data).hexdigest()


def verify_bytes(data, expected, name):
    if digest(data) != expected:
        raise ValueError(f"{name} failed SHA-256 verification")


def verify_backup(folder):
    manifest = (folder / "SHA256SUMS").read_bytes()
    marker = (folder / "pc-verified").read_text(encoding="ascii").strip()
    if digest(manifest) != marker:
        raise ValueError("The PC verification marker does not match the owner backup")
    rows = runpy.run_path(str(ROOT / "archive-maintenance-dump.py"))["manifest_rows"](manifest)
    for expected, name in rows:
        with (folder / name).open("rb") as stream:
            if hashlib.file_digest(stream, "sha256").hexdigest() != expected:
                raise ValueError(f"The owner backup failed verification: {name}")
    verify_bytes((folder / "nandc.img").read_bytes(), FACTORY_C, "Factory NANDC")


def kernel_parts(uimage, expected, offset):
    verify_bytes(uimage, expected, "Source kernel")
    header = acmimg.parse_uimage(uimage, "owner splash kernel")
    if not header["header_crc_ok"] or header["comp"] != 0:
        raise ValueError("Unexpected UIMAGE header")
    payload = header["payload"]
    if payload[offset:offset + 3] != b"\x1f\x8b\x08":
        raise ValueError("Unexpected zImage compression offset")
    decoded = zlib.decompressobj(31)
    raw = decoded.decompress(payload[offset:], 16 * 1024**2)
    if not decoded.eof:
        raise ValueError("Incomplete original gzip stream")
    return header, payload, raw, decoded.unused_data


def get_factory_frame(folder):
    c = acmimg.Fat12((folder / "nandc.img").read_bytes())
    _, _, raw, _ = kernel_parts(c.read_file("UIMAGE"), FACTORY_KERNEL, FACTORY_GZIP)
    frame = raw[FACTORY_FRAME:FACTORY_FRAME + FRAME]
    verify_bytes(frame, FACTORY_ART, "Factory Aero Dynamic Shape frame")
    if len(frame) != FRAME or any(frame[3::4]):
        raise ValueError("Unexpected factory BGRX raster")
    return frame


def owner_kernel(original, factory_frame):
    header, payload, raw, tail = kernel_parts(original, KIT_KERNEL, KIT_GZIP)
    old = raw[KIT_FRAME:KIT_FRAME + FRAME]
    verify_bytes(old, KIT_ART, "Kit Loading frame")
    if len(tail) != 52:
        raise ValueError("Unexpected zImage trailer")
    frame = factory_frame if factory_frame is not None else bytes(FRAME)
    decoded = raw[:KIT_FRAME] + frame + raw[KIT_FRAME + FRAME:]
    packed = gzip.compress(decoded, compresslevel=9, mtime=0)
    capacity = len(payload) - KIT_GZIP - len(tail)
    if len(packed) > capacity:
        raise ValueError("Owner painter exceeds the existing zImage slot")
    # head.S reads ISIZE from input_data_end - 4. Keep the gzip trailer at
    # that exact address. Use byte-aligned empty DEFLATE blocks for padding.
    # The early Linux inflater recognizes FNAME for the final 1?4 bytes.
    blocks, remainder = divmod(capacity - len(packed), 5)
    gzip_header = bytearray(packed[:10])
    if gzip_header[3] != 0:
        raise ValueError("Unexpected flags in regenerated kernel gzip stream")
    filename = b""
    if remainder:
        gzip_header[3] = 8
        filename = b"p" * (remainder - 1) + b"\0"
    packed = bytes(gzip_header) + filename + b"\x00\x00\x00\xff\xff" * blocks + packed[10:]
    new_payload = payload[:KIT_GZIP] + packed + tail
    if len(new_payload) != len(payload) or zlib.decompress(new_payload[KIT_GZIP:], 31) != decoded:
        raise ValueError("Owner kernel did not round trip")
    return acmimg.build_uimage(header, new_payload)


def build(folder, kit, assets, base_c, output, plain=False, previous=None):
    verify_backup(folder)
    baseline = base_c.read_bytes()
    verify_bytes(baseline, OWNER_C, "Production NANDC baseline")
    status = (assets / "bootstatus-owner").read_bytes()
    verify_bytes(status, OWNER_STATUS, "Owner bootstatus assembly")
    frame = None if plain else get_factory_frame(folder)
    fat = acmimg.Fat12(baseline)
    kernel = owner_kernel(fat.read_file("UIMAGE"), frame)
    template, entries = kit_installer(kit)
    ramdisk = production_ramdisk(template, entries,
                                 (assets / "init-release").read_text(encoding="ascii").encode("ascii"),
                                 status, (assets / "usb-poll-delay").read_bytes())
    fat.replace_file("UIMAGE", kernel)
    fat.replace_file("URAMDISK", ramdisk)
    fat.verify("UIMAGE", kernel)
    fat.verify("URAMDISK", ramdisk)
    content = bytes(fat.image)
    output.mkdir()
    (output / "nandc.img").write_bytes(content)
    prior = baseline if previous is None else previous.read_bytes()
    verify_bytes(prior, OWNER_C if previous is None else OWNER_SPLASH_C, "Previous installed NANDC")
    (output / "before-nandc.img").write_bytes(prior)
    (output / "owner-c-transition").write_bytes(
        f"{PRODUCTION_B} {digest(prior)} {digest(content)}\n".encode("ascii"))
    result = {"recipe": "owner-stock-splash-v2", "plain": plain,
              "nandc": digest(content), "UIMAGE": digest(kernel), "URAMDISK": digest(ramdisk),
              "factory_frame": None if frame is None else digest(frame),
              "base_nandc": OWNER_C}
    (output / "owner-splash-receipt.json").write_text(json.dumps(result, indent=2) + "\n", encoding="ascii")
    return result


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ("backup", "kit", "assets", "base_c", "output"):
        parser.add_argument(name, type=Path)
    parser.add_argument("--plain", action="store_true")
    parser.add_argument("--previous", type=Path)
    args = parser.parse_args()
    print(json.dumps(build(args.backup, args.kit, args.assets, args.base_c, args.output, args.plain, args.previous)))


if __name__ == "__main__":
    main()
