"""Pack the ARM file-backed installer replay ramdisk using owner-local tools."""
import argparse
import gzip
import stat
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import acmimg


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ("template", "busybox", "bootstatus", "out"):
        parser.add_argument(name, type=Path)
    args = parser.parse_args()
    template = acmimg.parse_uimage(args.template.read_bytes(), "ramdisk template")
    if not template["header_crc_ok"] or template["type"] != 3:
        parser.error("expected a valid legacy ramdisk uImage")
    source = Path(__file__).with_name("installer-init.sh")
    files = [
        ("bin", stat.S_IFDIR | 0o755, b""),
        ("bin/busybox", stat.S_IFREG | 0o755, args.busybox.read_bytes()),
        ("bootstatus", stat.S_IFREG | 0o755, args.bootstatus.read_bytes()),
        ("device-adapter.sh", stat.S_IFREG | 0o755, source.with_name("device-adapter.sh").read_text(encoding="utf-8").encode()),
        ("init", stat.S_IFREG | 0o755, source.read_text(encoding="utf-8").encode()),
    ]
    for name, _, data in files[1:3]:
        if data[:6] != bytes((127, 69, 76, 70, 1, 1)) or data[18:20] != bytes((40, 0)):
            parser.error(f"{name} must be a 32-bit ARM ELF file")
    archive = acmimg.pack_cpio([
        dict(ino=index, mode=mode, uid=0, gid=0, nlink=1, mtime=0, devmajor=0,
             devminor=0, rdevmajor=0, rdevminor=0, name=name, data=data)
        for index, (name, mode, data) in enumerate(files, 1)
    ])
    packed = acmimg.build_uimage(template, gzip.compress(archive, mtime=0))
    with args.out.open("xb") as output:
        output.write(packed)


if __name__ == "__main__":
    main()
