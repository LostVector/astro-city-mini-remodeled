"""Fetch exact Debian compiler source bundles before applying package patches."""
import argparse
from hashlib import sha256
from pathlib import Path
import subprocess
from urllib.request import urlretrieve

SOURCES = {
    "g/gcc-12/gcc-12_12.2.0-14": "b11f8eca97c60a8e55f0cfd4dffdd52560698909fdcde3eacb5241ce1f1f09ad",
    "b/binutils/binutils_2.40-2": "cd75da7829d819189ba6154d408666373b307e222b393223804c4c4a7156f421",
}


SYSROOT_AND_HOST_SOURCES = {
    "g/glibc/glibc_2.36-8": "6004f64f66a4ba78ed5dffaca842061717de8b02f42085d093ae8439a4285754",
    "l/linux/linux_6.1.4-1": "1af54c6bb19c7b2205692d7f990f24def643dd1da1fdcbdac2b6a6dccaa016e9",
    "c/cross-toolchain-base/cross-toolchain-base_66": "5f34fa0360f5f4c345557ba22941b2b98e45ae4986ad8250220f85c6603e1148",
    "g/gcc-12-cross/gcc-12-cross_15": "7a953ee063286c0a5d17d790e3f348f71d0809dfeafa4f86395f68868bc2dbed",
    "g/gcc-12/gcc-12_12.2.0-14+deb12u1": "3aed0b189189c744dc9f4b74798a51d3e512ea85e492568db788a927c88e20ba",
    "g/gcc-mingw-w64/gcc-mingw-w64_25.2": "e13b26127b841fce135df476b207db9ddd542153d7bd5abbb28e81d412a65522",
    "m/mingw-w64/mingw-w64_10.0.0-3": "8ea9e74761e39cf6fc93be1f254ef105b847a85a1fc6fdb09cbf16d6e4411b8a",
}


def fetch(url, path, digest):
    if not path.exists():
        partial = path.with_suffix(path.suffix + ".part")
        urlretrieve(url, partial)
        if sha256(partial.read_bytes()).hexdigest() != digest:
            raise ValueError(f"incorrect source digest: {path.name}")
        partial.replace(path)
    if sha256(path.read_bytes()).hexdigest() != digest:
        raise ValueError(f"incorrect cached source digest: {path.name}")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--corresponding", action="store_true", help="download release source archives without extracting")
    args = parser.parse_args()
    sources = SOURCES | SYSROOT_AND_HOST_SOURCES if args.corresponding else SOURCES
    for source, digest in sources.items():
        url = "https://deb.debian.org/debian/pool/main/" + source
        dsc = Path(source).name + ".dsc"
        fetch(url + ".dsc", Path(dsc), digest)
        records = Path(dsc).read_text().split("Checksums-Sha256:\n", 1)[1].split("Files:", 1)[0]
        for row in records.splitlines():
            digest, _, filename = row.split()
            fetch(url.rsplit("/", 1)[0] + "/" + filename, Path(filename), digest)
        directory = Path(dsc.removesuffix(".dsc"))
        if not args.corresponding and not directory.exists():
            subprocess.run(["dpkg-source", "-x", dsc, str(directory)], check=True)


if __name__ == "__main__":
    main()
