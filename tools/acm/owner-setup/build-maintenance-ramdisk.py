"""Build the isolated kit #31 maintenance initramfs."""
import argparse
import lzma
from pathlib import Path
import stat

from setup_image import acmimg


PINS = """r1b_b=b5700e2924a09cf59dc1d46055523807b8aeefacc39df6ee205a9f7d9c08a6bf
r1b_c=01f2ab79bf7dac48c118de90b2cba62ffcc6aa81d61616a9d0c34fbfb355d877
factory_b=0ea0a7b96e79c1191e740d66d097ab4b5f6c0571f41b4e29f41a69af87a8ff0f
factory_c=173845795aab12589c8c0b3c5249809487fc1026a7f113fcc005db5b70026ddd
production_b=b5700e2924a09cf59dc1d46055523807b8aeefacc39df6ee205a9f7d9c08a6bf
production_c=ed73652c7c6e4172b053a124884aab533c125766bdc8de0736d6d7679f95ee8d
production_pairs=9b79eed71d14def7608f9dcd0733f8f9d1ded4e1eddb30d9795deeb843016d9b
owner_c=6884253b3803077b9cf75d63d5764af8cb8956059c4d1d1a0cd40dece768ab52
owner_prefix=e88c2f74201d0105488cef3aa9b2d22dd9108e4f6906e645fef757d4492f3c34
owner_splash_c=6761c8774c026ee3edf0b1fb120dae0db8303d12bbe4ebe4056db3bb5049e368
owner_splash_pairs=7e1ef4a08b1ee9327b4898315bece2b6f4624682b682646ae8b484fcb781bab4
owner_center_c=3b55636474b5996ab117f3bedd8b6797a504eb37a8339bb5bbf21233adb3f91e
owner_center_pairs=bd3b6328fecbe6e7958639a01b05ef4ff2b37ac2a74241577d1a6ba88a42e953
owner_pairs=207202df1fb2159e2c87f43f2c454c7ceda55b4d4b48117c8de3a0c8fa7a67c8
"""


def build(template, busybox, bootstatus, delivery=None):
    root = Path(__file__).parent
    files = {"bin/busybox": busybox, "bootstatus": bootstatus}
    for name, data in files.items():
        if data[:6] != b"\x7fELF\x01\x01" or data[18:20] != b"\x28\0":
            raise ValueError(f"{name} must be ARM ELF")
    scripts = ("maintenance-job.sh", "maintenance-progress.sh", "device-adapter.sh", "installer-init.sh")
    files.update({name: (root / name).read_text(encoding="utf-8").encode() for name in scripts})
    files["init"] = (root / "maintenance-init.sh").read_text(encoding="utf-8").encode()
    files["maintenance-pins.sh"] = PINS.encode()
    if delivery is not None:
        for name in ("nandc.img", "before-nandc.img", "owner-c-transition", "allowed-pairs"):
            files["center-" + name] = (delivery / name).read_bytes()
    paths = [(name, stat.S_IFDIR | 0o755, b"", 0, 0)
             for name in ("bin", "dev", "proc", "sys", "boot")]
    paths.append(("dev/console", stat.S_IFCHR | 0o600, b"", 5, 1))
    paths.extend((name, stat.S_IFREG | 0o755, data, 0, 0) for name, data in files.items())
    archive = acmimg.pack_cpio([
        dict(ino=i, mode=mode, uid=0, gid=0, nlink=1, mtime=0, devmajor=0,
             devminor=0, rdevmajor=major, rdevminor=minor, name=name, data=data)
        for i, (name, mode, data, major, minor) in enumerate(paths, 1)
    ])
    return acmimg.build_uimage(template, lzma.compress(archive, check=lzma.CHECK_CRC32, preset=6))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ("template", "busybox", "bootstatus", "output"):
        parser.add_argument(name, type=Path)
    args = parser.parse_args()
    blob = args.template.read_bytes()
    if acmimg.sha256(blob) != "8fe094daa0f013d8d9f38277e3397f1210250f3363e792740ac7f7244b7a8081":
        parser.error("unexpected kit template")
    template = acmimg.parse_uimage(blob, "maintenance")
    output = build(template, args.busybox.read_bytes(), args.bootstatus.read_bytes())
    with args.output.open("xb") as stream:
        stream.write(output)
    print(acmimg.sha256(output))


if __name__ == "__main__":
    main()
