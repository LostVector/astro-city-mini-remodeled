"""Build owner setup candidate partition files from the qualified factory dump."""
import argparse
import hashlib
import struct
import sys
import zlib
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import acmimg
from setup_image import persistent_kernel, validate_kit

ENV_SIZE = 128 * 1024
FACTORY = {
    "nandb": "0ea0a7b96e79c1191e740d66d097ab4b5f6c0571f41b4e29f41a69af87a8ff0f",
    "nandc": "173845795aab12589c8c0b3c5249809487fc1026a7f113fcc005db5b70026ddd",
}
PARTITIONS = "boot-res@nanda:env@nandb:boot@nandc:rootfs@nandd:savedata@nande:misc@nandf:UDISK@nandg"
USB_ARGS = ("setenv bootargs console=${console} ramfs rdinit=/init root=/dev/sda1 "
            "ion_cma_512m=64m ion_cma_1g=176m ion_carveout_512m=96m "
            "ion_carveout_1g=150m coherent_pool=4m loglevel=${loglevel} partitions=${partitions}")
USB_BOOT = "fatload sunxi_flash 2 43800000 uImage; bootm 0x43800000 0x48000000"
BOOT_CMD = ("if fatload sunxi_flash 2 48000000 uRamdisk; then run setargs_usb boot_usb; "
            "else run setargs_nand boot_normal; fi")


def checked_stock(data, kind):
    if hashlib.sha256(data).hexdigest() != FACTORY[kind]:
        raise ValueError(f"unknown factory {kind} image")


def build_nandb(stock):
    checked_stock(stock, "nandb")
    env = stock[4:ENV_SIZE]
    if zlib.crc32(env) != struct.unpack_from("<I", stock)[0]:
        raise ValueError("invalid environment CRC")
    records, padding = env.split(b"\0\0", 1)
    if any(padding):
        raise ValueError("unexpected environment padding")
    lines = records.decode("ascii").split("\0")
    # Match the installed legacy record order, including the duplicate bootcmd.
    # The stock command's first occurrence remains as in the legacy image.
    i = lines.index("loglevel=0")
    lines[i:i+1] = ["loglevel=2", f"partitions={PARTITIONS}"]
    i = next(i for i, record in enumerate(lines) if record.startswith("boot_normal="))
    lines[i:i] = [f"setargs_usb={USB_ARGS}", f"boot_usb={USB_BOOT}", f"bootcmd={BOOT_CMD}"]
    payload = ("\0".join(lines) + "\0\0").encode("ascii").ljust(ENV_SIZE - 4, b"\0")
    return struct.pack("<I", zlib.crc32(payload)) + payload + stock[ENV_SIZE:]


def add_ramdisk(fat, content):
    for index in range(fat.root_entries):
        offset = fat.root_start + index * 32
        if fat.image[offset] == 0:
            break
    else:
        raise ValueError("factory FAT root is full")
    fat.image[offset:offset+32] = b"URAMDISK   \x20" + bytes(20)
    fat.replace_file("URAMDISK", content)


def expand_factory_fat(stock):
    """Grow the known 4 MiB factory FAT12 filesystem within its 8 MiB dump."""
    fat = acmimg.Fat12(stock)
    sectors = 6 * 1024 * 1024 // fat.bps
    fat_sectors = 9
    delta_sectors = (fat_sectors - fat.fat_size) * fat.nfats
    prior_end = fat.total * fat.bps
    shift = delta_sectors * fat.bps
    image = bytearray(stock)
    struct.pack_into("<H", image, 19, sectors)
    struct.pack_into("<H", image, 22, fat_sectors)
    for index in range(fat.nfats):
        start = fat.fat_start + index * fat.fat_size * fat.bps
        dest = fat.fat_start + index * fat_sectors * fat.bps
        table = stock[start:start + fat.fat_size * fat.bps]
        image[dest:dest + fat_sectors * fat.bps] = table.ljust(fat_sectors * fat.bps, bytes(1))
    image[fat.root_start + shift:prior_end + shift] = stock[fat.root_start:prior_end]
    return acmimg.Fat12(image)


def build_nandc(stock, kernel, ramdisk, *, keep_factory_fat=False):
    checked_stock(stock, "nandc")
    for name, image in (("kernel", kernel), ("ramdisk", ramdisk)):
        parsed = acmimg.parse_uimage(image, name)
        if not parsed["header_crc_ok"]:
            raise ValueError(f"invalid {name} uImage")
    fat = acmimg.Fat12(stock)
    cluster_bytes = fat.spc * fat.bps
    needed = sum((len(data) + cluster_bytes - 1) // cluster_bytes for data in (kernel, ramdisk))
    old_kernel = fat.read_file("UIMAGE")
    available = sum(fat.fat_get(c) == 0 for c in range(2, fat.num_clusters + 2))
    available += (len(old_kernel) + cluster_bytes - 1) // cluster_bytes
    if needed > available:
        if keep_factory_fat:
            raise ValueError('kernel and ramdisk exceed factory FAT capacity')
        fat = expand_factory_fat(stock)
    fat.replace_file("UIMAGE", kernel)
    add_ramdisk(fat, ramdisk)
    fat.verify("UIMAGE", kernel)
    fat.verify("URAMDISK", ramdisk)
    return bytes(fat.image)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("factory", type=Path)
    parser.add_argument("kernel", type=Path, help="a baseline uImage or an ACM-CFW kit directory")
    parser.add_argument("ramdisk", type=Path)
    parser.add_argument("output", type=Path)
    parser.add_argument('--keep-factory-fat', action='store_true')
    args = parser.parse_args()
    try:
        if args.kernel.is_dir():
            validate_kit(args.kernel)
            kernel = persistent_kernel(args.kernel)
        else:
            kernel = args.kernel.read_bytes()
        images = {
            "nandb": build_nandb((args.factory / "nandb.img").read_bytes()),
            "nandc": build_nandc((args.factory / "nandc.img").read_bytes(),
                                 kernel, args.ramdisk.read_bytes(),
                                 keep_factory_fat=args.keep_factory_fat),
        }
        args.output.mkdir()
        for name, data in images.items():
            path = args.output / f"{name}.img"
            path.write_bytes(data)
            print(f"{hashlib.sha256(data).hexdigest()}  {path}")
    except (OSError, ValueError) as error:
        parser.exit(1, f"{error}\n")


if __name__ == "__main__":
    main()
