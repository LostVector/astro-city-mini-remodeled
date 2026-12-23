"""Rebuild the RAM loader from the pinned NAND-derived v5f memboot."""
import argparse
import hashlib
from pathlib import Path
import struct


BASE_SHA = "6fde8a43b369ee0ad420589b5b4fa849c5757c748b50a2effa5f6944a086516e"
BOOTARGS = (
    b"console=ttyS0,115200 ramfs rdinit=/init ion_cma_512m=64m ion_cma_1g=176m "
    b"ion_carveout_512m=96m ion_carveout_1g=150m coherent_pool=4m loglevel=2 "
    b"partitions=boot-res@nanda:env@nandb:boot@nandc:rootfs@nandd:savedata@nande:misc@nandf:UDISK@nandg"
)


def checksum(blob):
    data = bytearray(blob)
    struct.pack_into("<I", data, 12, 0x5f0a6c39)
    return sum(word for word, in struct.iter_unpack("<I", data)) & 0xffffffff


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("base", type=Path)
    parser.add_argument("out", type=Path)
    args = parser.parse_args()
    original = args.base.read_bytes()
    if hashlib.sha256(original).hexdigest() != BASE_SHA:
        parser.error("unexpected NAND-derived loader SHA-256")
    assert checksum(original) == struct.unpack_from("<I", original, 12)[0]
    start, end = 0xADBB2, 0xADD70
    env = original[start:end].split(b"\0\0", 1)[0].split(b"\0")
    old = next(entry for entry in env if entry.startswith(b"bootargs="))
    assert old.replace(b" root=/dev/sda1", b"").removesuffix(b" panic=0") == b"bootargs=" + BOOTARGS
    packed = b"\0".join(b"bootargs=" + BOOTARGS if item == old else item for item in env) + b"\0\0"
    assert len(packed) <= end - start and b"bootcmd=bootm 0x43800000 0x48000000" in env
    data = bytearray(original)
    data[start:end] = packed.ljust(end - start, b"\0")
    struct.pack_into("<I", data, 12, checksum(data))
    assert data[:12] == original[:12] and data[16:start] == original[16:start]
    assert data[end:] == original[end:] and checksum(data) == struct.unpack_from("<I", data, 12)[0]
    with args.out.open("xb") as output:
        output.write(data)
    print(hashlib.sha256(data).hexdigest(), BOOTARGS.decode())


if __name__ == "__main__":
    main()
