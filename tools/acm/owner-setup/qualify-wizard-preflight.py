"""Offline preflight regression checks with local verified kit and ROM fixtures."""
import argparse
from pathlib import Path
import shutil
import tempfile
import zipfile

from wizard_preflight import BACKUP_PREFIX, REQUIRED_KIT, scan


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ("kit", "vf2", "daytona"):
        parser.add_argument(name, type=Path)
    args = parser.parse_args()
    with tempfile.TemporaryDirectory() as directory:
        base = Path(directory)
        folder = base / "setup"
        folder.mkdir()
        (folder / "usb-release/boot").mkdir(parents=True)
        (folder / "usb-release/vf2/runtime").mkdir(parents=True)
        for file in ("boot/batocera", "vf2/runtime/vf2-acm", "vf2/runtime/daytona-acm"):
            (folder / "usb-release" / file).touch()
        index = 0

        def preflight():
            nonlocal index
            index += 1
            scratch = base / str(index)
            scratch.mkdir()
            return scan(folder, scratch)

        archive = folder / "unrelated.zip"
        with zipfile.ZipFile(archive, "w") as output:
            output.writestr("readme.txt", "unrelated")
        buried = folder / (BACKUP_PREFIX + "fixture")
        (buried / "data").mkdir(parents=True)
        for name in REQUIRED_KIT:
            shutil.copyfile(args.kit / "data" / name, buried / "data" / name)
        shutil.copyfile(args.vf2, buried / "ignored.zip")
        rows, _ = preflight()
        assert all(not rows[label][0] for label in ("ACM-CFW kit", "Virtua Fighter 2 (vf2.zip, Version 2.1) · MAME 0.289", "Daytona USA (daytona.zip, Revision A) · MAME 0.289"))
        print("PASS missing kit, wrong ROM, unrelated ZIP, ignored backup directory")

        shutil.copyfile(args.vf2, folder / "arbitrary-one.zip")
        shutil.copyfile(args.daytona, folder / "arbitrary-two.zip")
        buried.rename(folder / "different-extracted-name")
        rows, found = preflight()
        assert all(ok for ok, _ in rows.values()) and found[0] == folder / "different-extracted-name"
        assert found[1].name == "vf2.zip" and found[2].name == "daytona.zip"
        print("PASS extracted kit and content-based ROM discovery with arbitrary names")

        local_kit = folder / "different-extracted-name"
        with zipfile.ZipFile(folder / "arbitrary-kit.zip", "w", compression=zipfile.ZIP_DEFLATED) as output:
            for name in REQUIRED_KIT:
                output.write(local_kit / "data" / name, f"nested/kit/data/{name}")
        local_kit.rename(base / "hidden-kit")
        rows, found = preflight()
        assert all(ok for ok, _ in rows.values()) and rows["ACM-CFW kit"][1] == "arbitrary-kit.zip"
        assert (found[0] / "data/install_uRamdisk").exists()
        print("PASS original ZIP structure extracted by content")


if __name__ == "__main__":
    main()
