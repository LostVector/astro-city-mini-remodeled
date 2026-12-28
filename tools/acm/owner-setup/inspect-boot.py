"""Report boot route and logo fingerprints for the known owner test fixtures."""
import argparse
import hashlib
import io
import lzma
import re
import struct
import sys
from pathlib import Path

from PIL import Image

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import acmimg


def factory_bitmap(image):
    bps = struct.unpack_from("<H", image, 11)[0]
    spc = image[13]
    reserved = struct.unpack_from("<H", image, 14)[0]
    fat_count = image[16]
    root_entries = struct.unpack_from("<H", image, 17)[0]
    fat_sectors = struct.unpack_from("<H", image, 22)[0]
    root = (reserved + fat_count * fat_sectors) * bps
    data = root + ((root_entries * 32 + bps - 1) // bps) * bps
    for offset in range(root, root + root_entries * 32, 32):
        if image[offset:offset + 11] == b"BOOTLOGOBMP":
            break
    else:
        raise ValueError("BOOTLOGO.BMP is missing")
    cluster, size = struct.unpack_from("<HI", image, offset + 26)
    output = bytearray()
    seen = set()
    while len(output) < size:
        if cluster < 2 or cluster >= 0xfff8 or cluster in seen:
            raise ValueError("invalid BOOTLOGO.BMP FAT16 chain")
        seen.add(cluster)
        offset = data + (cluster - 2) * spc * bps
        end = offset + spc * bps
        if end > len(image):
            raise ValueError("BOOTLOGO.BMP references beyond owner backup")
        output += image[offset:end]
        cluster = struct.unpack_from("<H", image, reserved * bps + cluster * 2)[0]
    return bytes(output[:size])


def report_strip(label, image):
    if image.size != (480, 800):
        raise ValueError(f"unexpected portrait dimensions for {label}")
    pixels = image.convert("RGB").transpose(Image.Transpose.ROTATE_90).crop(
        (130, 380, 670, 450)).tobytes()
    value = 2166136261
    for byte in pixels:
        value = ((value ^ byte) * 16777619) & 0xffffffff
    print(f"{label} strip SHA-256 {hashlib.sha256(pixels).hexdigest()} FNV-1a {value:08x}")


def embedded_candidate_logo(kernel):
    # This offset is from the pinned legacy R1b kernel and is not universal.
    digest = "b069a56c693b5e7a06ba4032606e8b302251259d3d3156f9013b22d4d5c343aa"
    if hashlib.sha256(kernel).hexdigest() != digest:
        raise ValueError("candidate logo offset is qualified only for the legacy R1b kernel")
    packed = acmimg.parse_uimage(kernel, "R1b")["payload"]
    offset = 13608
    raw = lzma.LZMADecompressor().decompress(packed[offset:])
    start = 0x563a18
    return Image.frombytes("RGB", (480, 800), raw[start:start+1536000], "raw", "BGRX")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("factory", type=Path)
    parser.add_argument("candidate", type=Path)
    args = parser.parse_args()
    logo = factory_bitmap((args.factory / "nanda.img").read_bytes())
    print(f"factory BOOTLOGO.BMP SHA-256 {hashlib.sha256(logo).hexdigest()}")
    report_strip("factory nanda / BOOTLOGO.BMP", Image.open(io.BytesIO(logo)))
    for label, directory in (("factory", args.factory), ("candidate", args.candidate)):
        env = (directory / "nandb.img").read_bytes()[4:131072].split(bytes(2), 1)[0]
        for field in env.decode("ascii").split(chr(0)):
            if field.startswith(("bootcmd=", "boot_normal=", "setargs_nand=", "setargs_usb=", "boot_usb=")):
                print(label, field)
        fat = acmimg.Fat12((directory / "nandc.img").read_bytes())
        for name in ("UIMAGE", "URAMDISK"):
            try:
                data = fat.read_file(name)
            except SystemExit as error:
                if str(error) != f"{name} not found in the FAT image":
                    raise
                print(label, error)
                continue
            header = acmimg.parse_uimage(data, f"{label}/{name}")
            print(f"{label} {name} {len(data)} bytes load={header['load']:08x} "
                  f"entry={header['ep']:08x} SHA-256 {hashlib.sha256(data).hexdigest()}")
        if label == "candidate":
            report_strip("R1b kernel logo", embedded_candidate_logo(fat.read_file("UIMAGE")))


if __name__ == "__main__":
    main()
