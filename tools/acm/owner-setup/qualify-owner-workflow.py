"""Exercise owner staging and the mock FEL path on a disposable FAT32 image."""
import argparse
from pathlib import Path
import subprocess
import sys
import tempfile

from owner_workflow import check_inputs, copy_stage, digest, installed_receipt, INSTALL, JOB
from owner_payload import materialize
from setup_image import blank_fat32, mtools, ROOT


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ("kit", "vf2", "daytona", "release", "assets", "output"):
        parser.add_argument(name, type=Path)
    args = parser.parse_args()
    args.output.mkdir()
    with tempfile.TemporaryDirectory() as directory:
        root = Path(directory)
        stage, volume = root / "stage", root / "volume"
        stage.mkdir()
        volume.mkdir()
        inputs = root / "generated"
        materialize(args.kit, args.assets, inputs)
        check_inputs(args.kit, args.vf2, args.daytona, args.release, inputs / INSTALL, stage)
        copy_stage(stage, volume)
        assert (volume / JOB).read_bytes() == b"owner-install"
        assert not (volume / INSTALL / "target/nandb.img").exists()
        image = (args.output / "stick.img").resolve()
        blank_fat32(image)
        for folder in volume.iterdir():
            mtools("mcopy", image, "-s", folder, "::/")
        for path in volume.rglob("*"):
            if path.is_file():
                copy = root / "readback"
                mtools("mcopy", image, "::/" + path.relative_to(volume).as_posix(), copy)
                assert digest(copy) == digest(path), path
                copy.unlink()
        for game in ("VF2", "DAYTONA"):
            mtools("mdir", image, f"::/vf2/savedata/{game}")
        install_log = volume / "vf2/maint/owner-install.log"
        install_log.write_text("exit=0\n")
        (volume / INSTALL / "journal").write_text("committed\n")
        assert installed_receipt(volume)
        (volume / "vf2/savedata/VF2/keep.sav").write_bytes(b"owner save")
        copy_stage(stage, volume, update=True)
        assert (volume / "vf2/savedata/VF2/keep.sav").read_bytes() == b"owner save"
        assert installed_receipt(volume)
        print("PASS FAT32 staged files, two save directories and stick-only update", flush=True)
        review = root / "review"
        subprocess.run([sys.executable, str(ROOT / "prepare-kit-ram-test.py"), args.kit,
                        inputs / "u-boot-kit-nandargs.bin", inputs / "kit-owner-setup-uramdisk", review],
                       check=True)
        subprocess.run([sys.executable, str(ROOT / "run-kit-arm.py"), review / "fel-review.json",
                        args.output / "mock-fel.txt", "--mock"], check=True)


if __name__ == "__main__":
    main()
