"""Reproduce owner installation targets from the verified kit and source build."""
import argparse
import hashlib
import lzma
from pathlib import Path
import runpy
import stat

from setup_image import ROOT, acmimg, installation_member, kit_installer, persistent_kernel, validate_kit


PREFIX_SHA = "e88c2f74201d0105488cef3aa9b2d22dd9108e4f6906e645fef757d4492f3c34"
REVIEWED_C = "ed73652c7c6e4172b053a124884aab533c125766bdc8de0736d6d7679f95ee8d"
REVIEWED_RAMDISK = "4840769d224d345d9dab18137f2ea5b926ec1dbfb390686ad3f6aff311265c65"
OWNER_RAMDISK = "d448a581c4ebbaf7149d478cf730a63ee9fd26c696f14ad7273e7510b8f11841"
OWNER_C = "6884253b3803077b9cf75d63d5764af8cb8956059c4d1d1a0cd40dece768ab52"
OWNER_SPLASH_C = "6761c8774c026ee3edf0b1fb120dae0db8303d12bbe4ebe4056db3bb5049e368"
OWNER_CENTER_C = "3b55636474b5996ab117f3bedd8b6797a504eb37a8339bb5bbf21233adb3f91e"
FACTORY_PAIR = (
    "173845795aab12589c8c0b3c5249809487fc1026a7f113fcc005db5b70026ddd "
    "0ea0a7b96e79c1191e740d66d097ab4b5f6c0571f41b4e29f41a69af87a8ff0f\n"
)
PRODUCTION_B = "b5700e2924a09cf59dc1d46055523807b8aeefacc39df6ee205a9f7d9c08a6bf"
OWNER_PAIRS = (FACTORY_PAIR + f"{OWNER_C} {PRODUCTION_B}\n{OWNER_SPLASH_C} {PRODUCTION_B}\n{OWNER_CENTER_C} {PRODUCTION_B}\n").encode("ascii")


def factory_geometry(kit_c):
    """Initialize the known empty FAT12 geometry using the kit's identical BPB."""
    source = acmimg.Fat12(kit_c)
    if (source.bps, source.spc, source.reserved, source.nfats,
            source.root_entries, source.fat_size, source.total) != (512, 4, 1, 2, 512, 6, 8192):
        raise ValueError("unexpected FAT geometry in the kit")
    end = source.total * source.bps
    image = bytearray(len(kit_c))
    image[end:] = b"\xff" * (len(image) - end)
    image[:512] = kit_c[:512]
    for i in range(source.nfats):
        offset = source.fat_start + i * source.fat_size * source.bps
        image[offset:offset + 3] = b"\xf8\xff\xff"
    root = source.root_start
    image[root:root + 64] = kit_c[root:root + 64]
    # The original UIMAGE metadata uses the same timestamp as the volume.
    record = bytearray(image[root:root + 32])
    record[:12] = b"UIMAGE     \x20"
    image[root + 64:root + 96] = record
    image[root + 96:root + 108] = b"URAMDISK   \x20"
    return acmimg.Fat12(image)


def derive_c(kit_c, kernel, ramdisk):
    fat = factory_geometry(kit_c)
    fat.replace_file("UIMAGE", kernel)
    fat.replace_file("URAMDISK", ramdisk)
    fat.verify("UIMAGE", kernel)
    fat.verify("URAMDISK", ramdisk)
    return bytes(fat.image)


def production_ramdisk(template, entries, init, bootstatus, delay):
    # Use kit BusyBox only for the production boot applets. The maintenance
    # transaction requires the separate open-source toolbox.
    applets = ("ash", "cat", "cp", "dmesg", "mkdir", "mount", "mv", "sleep", "switch_root", "umount")
    files = {
        "bin": (stat.S_IFDIR | 0o755, b""),
        "dev": (stat.S_IFDIR | 0o755, b""),
        "tmp": (stat.S_IFDIR | 0o755, b""),
        "bin/busybox": (stat.S_IFREG | 0o755, installation_member(entries, "bin/busybox")),
        "init": (stat.S_IFREG | 0o755, init),
        "bootstatus": (stat.S_IFREG | 0o755, bootstatus),
        "usb-poll-delay": (stat.S_IFREG | 0o755, delay),
    }
    files.update({f"bin/{name}": (stat.S_IFLNK | 0o777, b"busybox") for name in applets})
    archive = acmimg.pack_cpio([
        dict(ino=i, mode=mode, uid=0, gid=0, nlink=1, mtime=0, devmajor=0, devminor=0,
             rdevmajor=0, rdevminor=0, name=name, data=data)
        for i, (name, (mode, data)) in enumerate(files.items(), 1)
    ])
    return acmimg.build_uimage(xz_header(template), lzma.compress(archive, check=lzma.CHECK_CRC32, preset=6))


def xz_header(template):
    header = bytearray(template["header"])
    header[31] = 0  # The kernel decompresses XZ; U-Boot passes the payload through.
    return dict(template, header=bytes(header), comp=0)


def materialize(kit, assets, output):
    """Build the unshipped images and prefix in a new PC-local directory."""
    validate_kit(kit)
    template, entries = kit_installer(kit)
    init = (assets / "init-release").read_text(encoding="ascii").encode("ascii")
    runtime = production_ramdisk(template, entries, init,
                                 (assets / "bootstatus-production").read_bytes(),
                                 (assets / "usb-poll-delay").read_bytes())
    candidate = derive_c(installation_member(entries, "data/nandc.img"), persistent_kernel(kit), runtime)
    prefix = installation_member(entries, "data/nandb.img")
    if any(acmimg.sha256(data) != expected for data, expected in (
        (runtime, OWNER_RAMDISK), (candidate, OWNER_C), (prefix, PREFIX_SHA),
    )):
        raise ValueError("Kit-derived production files do not match the pinned owner build.")
    memboot = runpy.run_path(str(ROOT / "build-kit-nandargs-memboot.py"))["build"](
        (kit / "data/u-boot-sun8iw5p1_memboot.bin").read_bytes())
    maintenance = runpy.run_path(str(ROOT / "build-maintenance-ramdisk.py"))["build"](
        xz_header(template), (assets / "busybox").read_bytes(), (assets / "bootstatus-maintenance").read_bytes())
    job = output / "owner-setup/kit-production"
    (job / "target").mkdir(parents=True)
    (job / "target/nandc.img").write_bytes(candidate)
    (job / "nandb.prefix").write_bytes(prefix)
    (job / "allowed-pairs").write_bytes(OWNER_PAIRS)
    (output / "u-boot-kit-nandargs.bin").write_bytes(memboot)
    (output / "kit-owner-setup-uramdisk").write_bytes(maintenance)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ("kit", "init", "bootstatus", "delay", "output"):
        parser.add_argument(name, type=Path)
    parser.add_argument("--reviewed-ramdisk", type=Path)
    args = parser.parse_args()
    validate_kit(args.kit)
    template, entries = kit_installer(args.kit)
    kit_c = installation_member(entries, "data/nandc.img")
    prefix = installation_member(entries, "data/nandb.img")
    if hashlib.sha256(prefix).hexdigest() != PREFIX_SHA:
        parser.error("kit environment prefix differs")
    if args.reviewed_ramdisk:
        runtime = args.reviewed_ramdisk.read_bytes()
        if hashlib.sha256(runtime).hexdigest() != REVIEWED_RAMDISK:
            parser.error("historical production ramdisk differs")
    else:
        runtime = production_ramdisk(template, entries, args.init.read_text(encoding="ascii").encode("ascii"),
                                     args.bootstatus.read_bytes(), args.delay.read_bytes())
    candidate = derive_c(kit_c, persistent_kernel(args.kit), runtime)
    if args.reviewed_ramdisk and hashlib.sha256(candidate).hexdigest() != REVIEWED_C:
        parser.error(f"historical production C differs: {acmimg.sha256(candidate)}")
    args.output.mkdir()
    for name, data in (("URAMDISK", runtime), ("nandc.img", candidate), ("nandb.prefix", prefix)):
        (args.output / name).write_bytes(data)
        print(f"{acmimg.sha256(data)}  {name}")


if __name__ == "__main__":
    main()
