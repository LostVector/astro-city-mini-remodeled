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
owner_c=6c5815f0e50f32aa6cb90159bc6382af444f194746524b50d91de4e26788a99e
owner_prefix=e88c2f74201d0105488cef3aa9b2d22dd9108e4f6906e645fef757d4492f3c34
owner_pairs=30e38fc30debe9ec2b9df860a5e7c07b0e1b885b69d7c019ef3cd025cef1f1e6
"""


def build(template, busybox, bootstatus):
    root = Path(__file__).parent
    files = {"bin/busybox": busybox, "bootstatus": bootstatus}
    for name, data in files.items():
        if data[:6] != b"\x7fELF\x01\x01" or data[18:20] != b"\x28\0":
            raise ValueError(f"{name} must be ARM ELF")
    scripts = ("maintenance-job.sh", "maintenance-progress.sh", "device-adapter.sh", "installer-init.sh")
    files.update({name: (root / name).read_text(encoding="utf-8").encode() for name in scripts})
    files["init"] = (root / "maintenance-init.sh").read_text(encoding="utf-8").encode()
    files["maintenance-pins.sh"] = PINS.encode()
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
