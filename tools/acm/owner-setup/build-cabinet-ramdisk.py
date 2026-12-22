"""Rebuild the first cabinet test ramdisk from the owner-local R1b archive."""
import argparse
import gzip
import lzma
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import acmimg


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ("template", "bootstatus", "out"):
        parser.add_argument(name, type=Path)
    parser.add_argument("--xz", action="store_true", help="package a kernel-decompressed XZ initramfs")
    parser.add_argument('--halt-without-stick', action='store_true')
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
    if args.halt_without_stick:
        init, = (entry for entry in entries if entry["name"].removeprefix("./") == "init")
        code = init["data"].decode("ascii")
        start = code.index("boot_internal() {")
        stop = code.index("do_mount() {", start)
        code = code[:start] + """boot_internal() {
    status_set test-halt 0
    echo "STICK NOT FOUND - TEST HALTED" >/dev/kmsg
    while :; do sleep 3600; done
}
""" + code[stop:]
        start = code.index("    # update the squashfs")
        stop = code.index("    # create an overlay on memory", start)
        code = code[:start] + code[stop:]
        init["data"] = code.encode("ascii")
    archive = acmimg.pack_cpio(entries)
    if acmimg.parse_cpio(archive) != entries:
        parser.error("ramdisk entries failed round-trip verification")
    if args.xz:
        payload = lzma.compress(archive, check=lzma.CHECK_CRC32, preset=6)
        if lzma.decompress(payload) != archive:
            parser.error("XZ payload failed round-trip verification")
        # IH_COMP_NONE tells legacy U-Boot to pass the initramfs bytes through.
        # The Linux initramfs unpacker recognizes XZ by the payload signature.
        header = bytearray(template["header"])
        header[31] = 0
        template["header"] = bytes(header)
    else:
        payload = gzip.compress(archive, mtime=0)
    packed = acmimg.build_uimage(template, payload)
    with args.out.open("xb") as output:
        output.write(packed)
    print(acmimg.sha256(packed))


if __name__ == "__main__":
    main()
