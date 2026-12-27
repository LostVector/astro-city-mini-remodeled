"""Build the reviewed RAM loader from the owner's ACM-CFW memboot."""
import argparse
import hashlib
from pathlib import Path
import struct


BASE_SHA = "6fde8a43b369ee0ad420589b5b4fa849c5757c748b50a2effa5f6944a086516e"
KIT_SHA = "e29219cb0c41ca05a1c3be710b03020121acff8c772c265137b7251638637b00"
OUTPUT_SHA = "5f2124b3ad1daf2f3335c4c6c76731a8f1baf236db5d988cf87f84dbae19256f"
BOOTARGS = (
    b"console=ttyS0,115200 ramfs rdinit=/init ion_cma_512m=64m ion_cma_1g=176m "
    b"ion_carveout_512m=96m ion_carveout_1g=150m coherent_pool=4m loglevel=2 "
    b"partitions=boot-res@nanda:env@nandb:boot@nandc:rootfs@nandd:savedata@nande:misc@nandf:UDISK@nandg"
)


def checksum(blob):
    data = bytearray(blob)
    struct.pack_into("<I", data, 12, 0x5f0a6c39)
    return sum(word for word, in struct.iter_unpack("<I", data)) & 0xffffffff


def build(original):
    if hashlib.sha256(original).hexdigest() not in (KIT_SHA, BASE_SHA):
        raise ValueError("unexpected ACM-CFW loader SHA-256")
    if checksum(original) != struct.unpack_from("<I", original, 12)[0]:
        raise ValueError("invalid ACM-CFW loader checksum")
    start, end = 0xADBB2, 0xADD70
    env = original[start:end].split(b"\0\0", 1)[0].split(b"\0")
    retained = (b"bootdelay", b"baudrate", b"console", b"nand_root", b"mmc_root", b"init")
    entries = [item for item in env if item.split(b"=", 1)[0] in retained]
    entries.extend((b"loglevel=2", b"bootargs=" + BOOTARGS, b"bootcmd=bootm 0x43800000 0x48000000"))
    packed = b"\0".join(entries) + b"\0\0"
    data = bytearray(original)
    data[start:end] = packed.ljust(end - start, b"\0")
    struct.pack_into("<I", data, 12, checksum(data))
    if hashlib.sha256(data).hexdigest() != OUTPUT_SHA:
        raise ValueError("derived RAM loader does not match the reviewed image")
    return bytes(data)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("base", type=Path)
    parser.add_argument("out", type=Path)
    args = parser.parse_args()
    try:
        data = build(args.base.read_bytes())
    except (OSError, ValueError) as error:
        parser.error(str(error))
    with args.out.open("xb") as output:
        output.write(data)
    print(hashlib.sha256(data).hexdigest(), BOOTARGS.decode())


if __name__ == "__main__":
    main()
