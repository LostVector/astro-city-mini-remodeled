"""Copy and verify the maintenance dump on the PC and emit its approval digest."""
import argparse
import hashlib
from pathlib import Path
import re
import shutil


def digest(path):
    with path.open("rb") as source:
        return hashlib.file_digest(source, "sha256").hexdigest()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("stick_dump", type=Path)
    parser.add_argument("new_pc_archive", type=Path)
    args = parser.parse_args()
    source = args.stick_dump.resolve()
    archive = args.new_pc_archive.resolve()
    if archive.anchor.casefold() == source.anchor.casefold() or source in archive.parents:
        parser.error("the archive must be on a separate PC volume")
    manifest = source / "SHA256SUMS"
    raw = manifest.read_bytes()
    rows = [re.fullmatch(r"([0-9a-f]{64})  (nand[a-g]\.img)", row)
            for row in raw.decode("ascii").splitlines()]
    if not all(rows) or len(rows) != 7 or {m[2] for m in rows} != {f"nand{x}.img" for x in "abcdefg"}:
        parser.error("expected one valid digest for each NAND partition")
    archive.mkdir()
    for match in rows:
        expected, name = match.groups()
        shutil.copyfile(source / name, archive / name)
        if digest(archive / name) != expected:
            parser.error(f"PC archive verification failed for {name}")
    (archive / "SHA256SUMS").write_bytes(raw)
    (archive / "pc-verified").write_bytes(hashlib.sha256(raw).hexdigest().encode("ascii") + b"\n")
    print(archive / "pc-verified")


if __name__ == "__main__":
    main()
