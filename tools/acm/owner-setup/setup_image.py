"""Validate owner input and produce a new FAT32 image without touching disks."""
import argparse
import hashlib
import json
import os
import shutil
import struct
import subprocess
import tempfile
import zipfile
import zlib
from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import acmimg

ROOT = Path(__file__).resolve().parent
KIT = {
    "sunxi-fel-handshake.exe": "7e27ca1513321ec332505c860dad81efdf52806a992d8ee5d019e1c4242ab1d6",
    "fes1.bin": "c52453e318ba23dd0160059f1b7c9d2af5bbc1d5f5c2385d3bca3f3f73cbfdd8",
    "u-boot-sun8iw5p1_memboot.bin": "e29219cb0c41ca05a1c3be710b03020121acff8c772c265137b7251638637b00",
    "uImage": "49d13a41bee06372f0247d2431b2314cceb595cca9cd47561d39cec8d3c6f4de",
}


def validate_kit(folder):
    for name, digest in KIT.items():
        path = folder / "data" / name
        if not path.is_file() or path.stat().st_size > 8 * 1024**2:
            raise ValueError(f"invalid kit file {name}")
        if hashlib.sha256(path.read_bytes()).hexdigest() != digest:
            raise ValueError(f"kit checksum mismatch for {name}")


def kit_installer(folder):
    """Return the verified legacy uImage header and archive without executing it."""
    path = folder / "data" / "install_uRamdisk"
    if path.stat().st_size != 6472174:
        raise ValueError("unrecognized legacy installer length")
    data = path.read_bytes()
    expected = "893afb063f17fae6d06d574ede872a2cf4e2e6ca5b7e3b8836a899d677e1cfc4"
    if hashlib.sha256(data).hexdigest() != expected:
        raise ValueError("unrecognized legacy installer checksum")
    image = acmimg.parse_uimage(data, "kit installer")
    return image, acmimg.parse_cpio(acmimg.gunzip_first(image["payload"]))


def installation_member(entries, name):
    return next(item["data"] for item in entries if item["name"] == name)


def persistent_kernel(folder):
    """Read and pin the kit's NAND kernel without executing the kit writer."""
    _, entries = kit_installer(folder)
    nandc = installation_member(entries, "data/nandc.img")
    kernel = acmimg.Fat12(nandc).read_file("UIMAGE")
    expected = "13286c3651b26ea2baad885ad7e6f56d748f117e8bb4aeee35556256c3f3dc60"
    if hashlib.sha256(kernel).hexdigest() != expected:
        raise ValueError("unrecognized persistent kernel checksum")
    return kernel


def normalize_roms(inputs, records, output, *, parent=None, requirement=None):
    required = {(int(row["crc32"], 16), row["size"]): row for row in records}
    names = {row["name"].casefold(): row["name"] for row in records}
    verified = {}
    damaged = set()
    wrong = set()
    sources = set()
    for path in inputs:
        try:
            if path.stat().st_size > 256 * 1024**2:
                continue
            with zipfile.ZipFile(path) as archive:
                for member in archive.infolist():
                    name = names.get(member.filename.replace("\\", "/").rsplit("/", 1)[-1].casefold())
                    row = required.get((member.CRC, member.file_size))
                    if not row:
                        if name:
                            wrong.add(name)
                        continue
                    name = row["name"]
                    if name in verified:
                        continue
                    if member.flag_bits & 1 or member.compress_type not in (0, 8):
                        damaged.add(name)
                        continue
                    try:
                        with archive.open(member) as stream:
                            data = stream.read(row["size"] + 1)
                    except (OSError, RuntimeError, ValueError, EOFError, zlib.error, zipfile.BadZipFile):
                        damaged.add(name)
                        continue
                    if (len(data) != row["size"] or zlib.crc32(data) != member.CRC
                            or hashlib.sha256(data).hexdigest() != row["sha256"]):
                        damaged.add(name)
                        continue
                    verified[name] = data
                    sources.add(path)
        except (OSError, ValueError, zipfile.BadZipFile):
            # A broken unrelated ZIP must not hide a complete set elsewhere.
            continue
    missing = [row["name"] for row in records if row["name"] not in verified]
    if missing:
        requirement = requirement or {}
        if damaged.intersection(missing):
            name = next(name for name in missing if name in damaged)
            raise ValueError(f"Damaged or unreadable file: {name}. Replace it with a verified copy.")
        io = requirement.get("io")
        if io in missing and io not in wrong and len(missing) == 1:
            device = requirement.get("io_device")
            if device:
                raise ValueError(f"Missing {io} from MAME's {device} device. Add {device}.zip from the same romset.")
            raise ValueError(f"Missing I/O board ROM {io}.")
        program = set(requirement.get("program", ()))
        if len(verified) >= len(records) // 2 and program and program.issubset(missing) and (wrong or len(missing) <= len(program) + 2):
            raise ValueError(f"This looks like another revision ({len(verified)} of {len(records)} files match). Add the required {parent} parent set.")
        if wrong.intersection(missing):
            name = next(name for name in missing if name in wrong)
            raise ValueError(f"Checksum mismatch: {name}. {len(verified)} of {len(records)} files match.")
        if parent and not verified:
            raise ValueError(f"No matching files found. Put the required {parent} set ZIPs beside Setup.")
        examples = ", ".join(([io] if io in missing else []) + [name for name in missing if name != io][:2])
        suffix = f" Add the complete {parent}.zip parent, including any missing board ROMs." if parent else ""
        raise ValueError(f"Missing {len(missing)} of {len(records)} files: {examples}.{suffix}")
    with zipfile.ZipFile(output, "x", zipfile.ZIP_DEFLATED) as archive:
        for row in records:
            archive.writestr(row["name"], verified[row["name"]])
    return len(sources)


def mtools(name, image, *args):
    executable = shutil.which(name)
    if not executable:
        raise ValueError(f"{name} is required to build the offline image")
    subprocess.run([executable, "-i", f"{image}@@1048576", *map(str, args)], check=True)


def blank_fat32(image):
    sectors = 2 * 1024**3 // 512
    start = 2048
    mbr = bytearray(512)
    struct.pack_into("<B3sB3sII", mbr, 446, 0, bytes((32,33,0)),
                     0x0c, bytes((254,255,255)), start, sectors-start)
    mbr[510:512] = bytes((85,170))
    with image.open("xb") as stream:
        stream.write(mbr)
        stream.truncate(sectors * 512)
    mtools("mformat", image, "-F", "-T", sectors-start, "-v", "ACM_SETUP", "::")


def prepare_image(payload, vf2, daytona, kit, output):
    if output.suffix.lower() != ".img" or output.exists() or output.is_symlink():
        raise ValueError("choose a new .img file")
    if str(output).startswith((chr(92)*2, "//")) or not output.parent.is_dir():
        raise ValueError("choose an image in an existing local folder")
    release = json.loads((ROOT / "rom-manifest.json").read_text(encoding="utf-8"))
    with tempfile.TemporaryDirectory(prefix="acm-owner-", dir=output.parent) as folder:
        temp = Path(folder)
        validate_kit(kit)
        persistent_kernel(kit)
        for title, inputs in (("vf2", vf2), ("daytona", daytona)):
            normalize_roms(inputs, release["sets"][title], temp / f"{title}.zip")
        image = temp / "candidate.img"
        blank_fat32(image)
        for name in ("boot", "vf2"):
            tree = payload / name
            if not tree.is_dir() or tree.is_symlink() or any(p.is_symlink() for p in tree.rglob("*")):
                raise ValueError(f"invalid staged payload tree: {tree}")
            mtools("mcopy", image, "-s", tree, "::/")
        mtools("mmd", image, "::/roms")
        mtools("mcopy", image, temp / "vf2.zip", temp / "daytona.zip", "::/roms/")
        for name in ("::/vf2/savedata", "::/vf2/savedata/VF2", "::/vf2/savedata/DAYTONA"):
            mtools("mmd", image, name)
        for name in ("vf2.zip", "daytona.zip"):
            reread = temp / "round-trip.zip"
            mtools("mcopy", image, f"::/roms/{name}", reread)
            if hashlib.sha256(reread.read_bytes()).digest() != hashlib.sha256((temp / name).read_bytes()).digest():
                raise ValueError(f"image verification failed for {name}")
            reread.unlink()
        os.link(image, output)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--payload", type=Path, required=True)
    parser.add_argument("--kit", type=Path, required=True)
    parser.add_argument("--vf2", type=Path, nargs="+", required=True)
    parser.add_argument("--daytona", type=Path, nargs="+", required=True)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    prepare_image(args.payload, args.vf2, args.daytona, args.kit, args.output)


if __name__ == "__main__":
    main()
