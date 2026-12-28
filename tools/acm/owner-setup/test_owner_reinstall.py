"""File-only regression checks for reinstalling on a factory-restored stick."""
import os
from pathlib import Path
import tempfile
import unittest

from owner_workflow import (
    INSTALL, JOB, clear_completed_reinstall, copy_stage, installed_receipt, mark_factory_restored,
    prepare_reinstall, restored_receipt,
)


class ReinstallTest(unittest.TestCase):
    def write_at(self, path, contents, stamp):
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(contents)
        os.utime(path, (stamp, stamp))

    def test_install_restore_reinstall_preserves_saves_and_backup(self):
        for records in (
            {"owner-restore.journal": "factory-restored\n"},
            {"owner-restore-C.log": "exit=0\n", "owner-restore-B.log": "exit=0\n"},
        ):
            with self.subTest(records=records), tempfile.TemporaryDirectory() as work:
                root = Path(work)
                stick = root / "stick"
                maint = stick / JOB.parent
                installed = stick / INSTALL
                install_log = maint / "owner-install.log"
                stage = root / "stage"
                save = stick / "vf2/savedata/VF2/slot.bin"
                self.write_at(installed / "journal", "committed\n", 1_700_000_000)
                self.write_at(install_log, "exit=0\n", 1_700_000_000)
                self.write_at(installed / "backup/nandc.img", "old backup", 1_700_000_000)
                self.write_at(save, "owner save", 1_700_000_000)
                self.write_at(stage / INSTALL / "target/nandc.img", "new install input", 1_700_000_000)
                self.assertTrue(installed_receipt(stick))
                for name, text in records.items():
                    self.write_at(maint / name, text, 1_700_000_010)
                self.assertTrue(restored_receipt(stick))
                self.assertFalse(installed_receipt(stick))

                mark_factory_restored(stick)
                prepare_reinstall(stick)
                copy_stage(stage, stick, reinstall=True)
                self.assertEqual((stick / JOB).read_text(), "owner-install")
                self.assertFalse((installed / "journal").exists())
                self.assertFalse(install_log.exists())
                pending = maint / "reinstall-pending"
                clear_completed_reinstall(stick)
                self.assertTrue(pending.is_file())
                self.assertEqual(save.read_text(), "owner save")
                prior, = installed.parent.glob("before-reinstall-*/kit-production/backup/nandc.img")
                self.assertEqual(prior.read_text(), "old backup")

                # The Mini may write the success receipt with an older clock than the PC.
                stamp = 1_600_000_000
                self.write_at(installed / "journal", "committed\n", stamp)
                self.write_at(install_log, "exit=0\n", stamp)
                self.assertTrue(installed_receipt(stick))
                self.assertFalse(restored_receipt(stick))
                clear_completed_reinstall(stick)
                self.assertFalse(pending.exists())

    def test_update_and_reinstall_preserve_existing_art_but_add_missing_files(self):
        for mode in ("update", "reinstall", "fresh"):
            with self.subTest(mode=mode), tempfile.TemporaryDirectory() as work:
                root = Path(work)
                stage, stick = root / "stage", root / "stick"
                image_dir = Path("vf2/stock/images/lang/3")
                art = image_dir / "custom.png"
                missing = image_dir / "missing.png"
                self.write_at(stage / art, "placeholder", 1_700_000_000)
                self.write_at(stage / missing, "new art", 1_700_000_000)
                self.write_at(stick / art, "owner art", 1_700_000_000)
                copy_stage(stage, stick, update=mode == "update", reinstall=mode == "reinstall")
                self.assertEqual((stick / art).read_text(), "placeholder" if mode == "fresh" else "owner art")
                self.assertEqual((stick / missing).read_text(), "new art")

    def test_one_phase_of_legacy_restore_does_not_mark_factory_restored(self):
        with tempfile.TemporaryDirectory() as work:
            stick = Path(work)
            maint = stick / JOB.parent
            self.write_at(stick / INSTALL / "journal", "committed\n", 1_700_000_000)
            self.write_at(maint / "owner-install.log", "exit=0\n", 1_700_000_000)
            self.write_at(maint / "owner-restore-C.log", "exit=0\n", 1_700_000_010)
            self.assertFalse(restored_receipt(stick))


if __name__ == "__main__":
    unittest.main()