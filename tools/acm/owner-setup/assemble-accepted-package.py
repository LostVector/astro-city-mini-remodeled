"""Assemble Setup with the USB files pinned in ACCEPTED-RELEASE.md."""
import argparse
from hashlib import sha256
from pathlib import Path
import re
import shutil

HERE = Path(__file__).resolve().parent
PINNED = HERE.parent / "ACCEPTED-RELEASE.md"
ROOTS = ("boot", "vf2/runtime")
DAYTONA_ENV = "vf2/runtime/daytona.env"


def inventory(root):
    return {
        path.relative_to(root).as_posix(): sha256(path.read_bytes()).hexdigest()
        for folder in ROOTS
        for path in (root / folder).rglob("*")
        if path.is_file()
    }


def verify(actual, expected):
    differences = [
        f"{name}: expected {expected.get(name, 'absent')}, got {actual.get(name, 'absent')}"
        for name in sorted(expected.keys() | actual.keys())
        if actual.get(name) != expected.get(name)
    ]
    if differences:
        raise SystemExit("\n".join(differences))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("previous_package", type=Path)
    parser.add_argument("output", type=Path)
    args = parser.parse_args()
    expected = {
        name: digest
        for digest, name in re.findall(
            r"^([0-9a-f]{64})  ((?:boot|vf2/runtime)/\S+)$",
            PINNED.read_text(encoding="utf-8"),
            re.MULTILINE,
        )
    }
    exe = "AstroCityMiniSetup.exe"
    previous = args.previous_package.resolve()
    output = args.output.resolve()
    if output.is_relative_to(previous) or output.exists():
        parser.error("output must be a new directory outside the previous package")
    if not (previous / exe).is_file() or not (previous / "_internal").is_dir():
        parser.error("previous_package must contain the Setup executable and _internal")
    source = previous / "usb-release"
    flags = HERE / "daytona.env"
    # All other bytes must already match the accepted package.
    verify(inventory(source) | {DAYTONA_ENV: sha256(flags.read_bytes()).hexdigest()}, expected)
    shutil.copytree(source, output / "usb-release")
    shutil.copyfile(flags, output / "usb-release" / DAYTONA_ENV)
    verify(inventory(output / "usb-release"), expected)

    package = output / "AstroCityMiniSetup"
    package.mkdir()
    shutil.copy2(previous / exe, package / exe)
    shutil.copytree(previous / "_internal", package / "_internal")
    shutil.copytree(output / "usb-release", package / "usb-release")
    verify(inventory(package / "usb-release"), expected)
    print(f"Both USB trees match all {len(expected)} pinned files")
    print(f"{sha256((package / exe).read_bytes()).hexdigest()}  {package / exe}")


if __name__ == "__main__":
    main()
