"""Exercise the packaged single-entry restore using the verified cabinet archive."""
import argparse
import hashlib
import lzma
import os
from pathlib import Path
import shutil
import subprocess
import tempfile

from setup_image import acmimg


def digest(path):
    with path.open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    for field in ("ramdisk", "install", "delta"):
        parser.add_argument(field, type=Path)
    args = parser.parse_args()
    image = acmimg.parse_uimage(args.ramdisk.read_bytes(), "owner restore")
    with tempfile.TemporaryDirectory() as folder:
        root = Path(folder)
        for item in acmimg.parse_cpio(lzma.decompress(image["payload"])):
            path = root / item["name"]
            if item["mode"] & 0o170000 == 0o040000:
                path.mkdir()
            elif item["mode"] & 0o170000 == 0o100000:
                path.write_bytes(item["data"])
                path.chmod(0o755)
        install = root / "owner-setup/kit-production"
        shutil.copytree(args.install, install)
        maint = root / "vf2/maint"
        shutil.copytree(args.delta / "vf2/maint", maint)
        live = root / "dev"
        for letter in "adefg":
            (live / f"nand{letter}").write_bytes(letter.encode())
        adapter = root / "device-adapter.sh"
        adapter.write_text(adapter.read_text().replace("%s/%s.img", "%s/%s"))
        env = dict(os.environ, ACM_MAINT_STATE=str(root / "state"),
                   ACM_MAINT_PROGRESS_DIR=str(root / "progress"),
                   ACM_MAINT_PINS=str(root / "maintenance-pins.sh"),
                   ACM_DEVICE_ADAPTER=str(adapter),
                   ACM_MAINT_PROGRESS_SCRIPT=str(root / "maintenance-progress.sh"),
                   ACM_FIXTURE_BUSYBOX=str(root / "bin/busybox"), ACM_FIXTURE_QEMU="qemu-arm-static")
        log = maint / "owner-restore.log"
        journal = maint / "owner-restore.journal"

        def run(expected):
            result = subprocess.run(["qemu-arm-static", root / "bin/busybox", "sh",
                                     root / "maintenance-job.sh", live, maint, install], env=env)
            assert result.returncode == expected, (result.returncode, log.read_text())
            assert all((live / f"nand{x}").read_bytes() == x.encode() for x in "adefg")
            log.unlink()

        for letter in "bc":
            shutil.copyfile(install / f"target/nand{letter}.img", live / f"nand{letter}")
        before = [digest(live / f"nand{x}") for x in "bc"]
        marker = maint / "pc-verified"
        saved_marker = marker.read_bytes()
        marker.write_bytes(b"wrong\n")
        run(14)
        assert not journal.exists()
        marker.write_bytes(saved_marker)
        committed = install / "journal"
        saved_journal = committed.read_bytes()
        committed.write_bytes(b"checkpoint-after-nandc\n")
        run(11)
        assert not journal.exists()
        committed.write_bytes(saved_journal)
        (install / "target-pair").write_text("unknown pair\n")
        run(12)
        assert not journal.exists()
        shutil.copyfile(args.install / "target-pair", install / "target-pair")
        assert [digest(live / f"nand{x}") for x in "bc"] == before
        run(0)
        assert journal.read_text().splitlines() == [
            "write-intent-nandc", "nandc-verified", "write-intent-nandb",
            "nandb-verified", "factory-restored",
        ]
        assert [digest(live / f"nand{x}") for x in "bc"] == [
            digest(install / f"backup/nand{x}.img") for x in "bc"
        ]
        assert committed.read_bytes() == saved_journal
        print("PASS exact cabinet restore, matching factory pair, order, unchanged original journal, three refusals")


if __name__ == "__main__":
    main()
