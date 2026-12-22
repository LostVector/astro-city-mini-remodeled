"""Rebuild the first cabinet test ramdisk from the owner-local R1b archive."""
import argparse
import gzip
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import acmimg


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ("template", "bootstatus", "out"):
        parser.add_argument(name, type=Path)
    args = parser.parse_args()
    original = args.template.read_bytes()
    if acmimg.sha256(original) != "8784c25993ff372cacd5c9612317f52f924582368e7c595319e7bc06544bad55":
        parser.error("unexpected owner-local R1b ramdisk template")
    template = acmimg.parse_uimage(original, "R1b ramdisk")
    entries = acmimg.parse_cpio(gzip.decompress(template["payload"]))
    matches = [entry for entry in entries if entry["name"].removeprefix("./") == "bootstatus"]
    binary = args.bootstatus.read_bytes()
    if len(matches) != 1 or binary[:6] != b"\x7fELF\x01\x01" or binary[18:20] != b"\x28\0":
        parser.error("expected one bootstatus entry and a 32-bit ARM replacement")
    matches[0]["data"] = binary
    archive = acmimg.pack_cpio(entries)
    if acmimg.parse_cpio(archive) != entries:
        parser.error("ramdisk entries failed round-trip verification")
    packed = acmimg.build_uimage(template, gzip.compress(archive, mtime=0))
    with args.out.open("xb") as output:
        output.write(packed)
    print(acmimg.sha256(packed))


if __name__ == "__main__":
    main()
