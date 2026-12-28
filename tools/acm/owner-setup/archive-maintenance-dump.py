"""Copy and verify the maintenance dump on the PC and emit its approval digest."""
import argparse
import hashlib
from pathlib import Path
import re
import shutil


def digest(path):
    with path.open("rb") as source:
        return hashlib.file_digest(source, "sha256").hexdigest()


def manifest_rows(raw):
    rows = [re.fullmatch(r"([0-9a-f]{64})  (nand[a-g]\.img)", row)
            for row in raw.decode("ascii").splitlines()]
    if not all(rows) or len(rows) != 7 or {m[2] for m in rows} != {f"nand{x}.img" for x in "abcdefg"}:
        raise ValueError("Expected one valid digest for each NAND partition.")
    return [match.groups() for match in rows]


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("stick_dump", type=Path)
    parser.add_argument("new_pc_archive", nargs="?", type=Path)
    parser.add_argument("--verify-only", action="store_true")
    args = parser.parse_args()
    source = args.stick_dump.resolve()
    raw = (source / "SHA256SUMS").read_bytes()
    rows = manifest_rows(raw)
    expected_marker = hashlib.sha256(raw).hexdigest().encode("ascii") + b"\n"
    if args.verify_only:
        if any(digest(source / name) != expected for expected, name in rows):
            parser.error("A NAND image failed verification.")
        if (source / "pc-verified").read_bytes() != expected_marker:
            parser.error("The PC verification marker does not match the backup.")
        return
    if not args.new_pc_archive:
        parser.error("select a new PC archive destination")
    archive = args.new_pc_archive.resolve()
    if archive.anchor.casefold() == source.anchor.casefold() or source in archive.parents:
        parser.error("the archive must be on a separate PC volume")
    archive.mkdir()
    for expected, name in rows:
        shutil.copyfile(source / name, archive / name)
        if digest(archive / name) != expected:
            parser.error(f"PC archive verification failed for {name}")
    (archive / "SHA256SUMS").write_bytes(raw)
    (archive / "pc-verified").write_bytes(expected_marker)
    print(archive / "pc-verified")


if __name__ == "__main__":
    main()
