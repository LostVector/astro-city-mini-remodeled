"""Prepare the exact kit #31 RAM-only FEL command list for review."""
import argparse
import json
import lzma
import sys
from pathlib import Path

from setup_image import acmimg, persistent_kernel, validate_kit


RAMDISK_SHA = "d70bc34a1eef8d45c06db581c5d7328f584c5457ab030d04575679bb77e2d08d"
MEMBOOT_SHA = "425f5f15dee05516e30e10eeddb19e43f81387186ac830633d1da2518dfc1e96"
FEL_SHA = "626a16c6fa8ff9638a52222452d7bed7f5922537f530494be4ba0845bca23203"


def checked(path, expected):
    digest = acmimg.sha256(path.read_bytes())
    if digest != expected:
        raise ValueError(f"unexpected SHA-256 for {path}")
    return digest


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ("kit", "memboot", "ramdisk", "output"):
        parser.add_argument(name, type=Path)
    args = parser.parse_args()
    try:
        validate_kit(args.kit)
        kernel = persistent_kernel(args.kit)
        fel = (args.kit / "data/sunxi-fel.exe").resolve()
        bootstrap = (args.kit / "data/fes1.bin").resolve()
        memboot = args.memboot.resolve()
        ramdisk = args.ramdisk.resolve()
        files = {
            str(fel): checked(fel, FEL_SHA),
            str(bootstrap): acmimg.sha256(bootstrap.read_bytes()),
            str(memboot): checked(memboot, MEMBOOT_SHA),
            str(ramdisk): checked(ramdisk, RAMDISK_SHA),
        }
        image = acmimg.parse_uimage(ramdisk.read_bytes(), "RAM-test initramfs")
        if image["type"] != 3 or image["comp"] != 0 or not image["header_crc_ok"]:
            raise ValueError("unexpected XZ initramfs wrapper")
        entries = acmimg.parse_cpio(lzma.decompress(image["payload"]))
        if sum(entry["name"].removeprefix("./") == "init" for entry in entries) != 1:
            raise ValueError("expected one runtime init")
        out = args.output.resolve()
        out.mkdir()
        kernel_path = out / "kit-persistent.uImage"
        kernel_path.write_bytes(kernel)
        files[str(kernel_path)] = acmimg.sha256(kernel)
        prefix = [str(fel), "-v", "-p"]
        commands = [
            ["write", "0x2000", str(bootstrap)],
            ["exe", "0x2000"],
            ["write", "0x43800000", str(kernel_path)],
            ["write", "0x48000000", str(ramdisk)],
            ["write", "0x47000000", str(memboot)],
            ["exe", "0x47000000"],
        ]
        manifest = {
            "status": "review-only",
            "sha256": files,
            "fel_argv": [prefix + command for command in commands],
        }
        (out / "fel-review.json").write_text(json.dumps(manifest, indent=2) + "\n",
                                             encoding="utf-8")
        print(out / "fel-review.json")
    except (OSError, ValueError, lzma.LZMAError) as error:
        parser.exit(1, f"{error}\n")


if __name__ == "__main__":
    main()
