from hashlib import sha256
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

import transaction_fixture as fixture

from transaction_fixture import PARTITIONS, WRITE_ORDER, install


class Transactions(unittest.TestCase):
    def run_case(self, fail=None, corrupt=False, unknown=False, already=False):
        with TemporaryDirectory() as temp:
            root = Path(temp)
            live, candidate, receipt = (root / name for name in ("live", "candidate", "receipt"))
            live.mkdir()
            candidate.mkdir()
            images = {name: name.encode() * 24 for name in PARTITIONS}
            target = {name: images[name][::-1] for name in WRITE_ORDER}
            for name in PARTITIONS:
                (live / f"{name}.img").write_bytes(target[name] if already and name in target else images[name])
            for name, data in target.items():
                (candidate / f"{name}.img").write_bytes(data)
            pair = tuple(sha256((target if already else images)[name]).hexdigest() for name in WRITE_ORDER)

            def stage(where):
                if where == fail:
                    if corrupt:
                        (live / "nandc.img").write_bytes(b"wrong")
                    else:
                        raise OSError("injected fault")

            if unknown:
                with self.assertRaisesRegex(ValueError, "unknown"):
                    install(live, candidate, receipt, set())
                self.assertFalse(receipt.exists())
                return
            outcome = install(live, candidate, receipt, {pair}, stage)
            wanted = target if outcome in ("committed", "already-installed") else images
            for name, data in images.items():
                self.assertEqual((live / f"{name}.img").read_bytes(), wanted.get(name, data))
            return outcome

    def test_complete(self):
        self.assertEqual(self.run_case(), "committed")

    def test_already_installed(self):
        self.assertEqual(self.run_case(already=True), "already-installed")

    def test_unknown(self):
        self.run_case(unknown=True)

    def test_before_first_write(self):
        self.assertEqual(self.run_case(fail="before-nandc"), "no-write")

    def test_only_c_written(self):
        self.assertEqual(self.run_case(fail="before-nandb"), "rollback-verified")

    def test_b_written(self):
        self.assertEqual(self.run_case(fail="after-nandb"), "rollback-verified")

    def test_corrupt_write(self):
        self.assertEqual(self.run_case(fail="after-nandc", corrupt=True), "rollback-verified")


class Faults(unittest.TestCase):
    def setUp(self):
        temp = TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        root = Path(temp.name)
        self.live = root / "live"
        self.candidate = root / "candidate"
        self.receipt = root / "receipt"
        self.live.mkdir()
        self.candidate.mkdir()
        self.original = b"stock" * 20
        self.updated = b"other" * 20
        for name in PARTITIONS:
            (self.live / f"{name}.img").write_bytes(self.original)
        for name in WRITE_ORDER:
            (self.candidate / f"{name}.img").write_bytes(self.updated)
        digest = sha256(self.original).hexdigest()
        self.allowed = {(digest, digest)}

    def run_install(self, stage=lambda _: None):
        return install(self.live, self.candidate, self.receipt, self.allowed, stage)

    def check_boot(self, c, b):
        self.assertEqual((self.live / "nandc.img").read_bytes(), c)
        self.assertEqual((self.live / "nandb.img").read_bytes(), b)

    def test_incomplete_candidate_is_refused(self):
        (self.candidate / "nandc.img").write_bytes(b"short")
        with self.assertRaisesRegex(ValueError, "length"):
            self.run_install()
        self.check_boot(self.original, self.original)

    def test_backup_failure_never_writes_live(self):
        with patch.object(fixture, "copy_image", side_effect=OSError("no space")):
            with self.assertRaisesRegex(OSError, "no space"):
                self.run_install()
        self.check_boot(self.original, self.original)

    def test_second_readback_failure_rolls_back(self):
        real_describe = fixture.describe
        seen = 0

        def after_c(path):
            nonlocal seen
            result = real_describe(path)
            if path == self.live / "nandc.img":
                seen += 1
                if seen == 2:
                    return {**result, "sha256": "injected"}
            return result

        def inject(stage):
            if stage == "after-nandc":
                patcher = patch.object(fixture, "describe", side_effect=after_c)
                patcher.start()
                self.addCleanup(patcher.stop)

        self.assertEqual(self.run_install(inject), "rollback-verified")
        self.check_boot(self.original, self.original)

    def test_unavailable_rollback_is_reported(self):
        def inject(stage):
            if stage == "after-nandc":
                (self.receipt / "backup" / "nandc.img").unlink()
                raise OSError("lost backup")
        self.assertEqual(self.run_install(inject), "rollback-failed")
        self.check_boot(self.updated, self.original)

    def test_interruption_leaves_intent_and_mixed_pair_is_refused(self):
        def interrupt(stage):
            if stage == "after-nandc":
                raise KeyboardInterrupt
        with self.assertRaises(KeyboardInterrupt):
            self.run_install(interrupt)
        self.assertIn('"event": "write-intent"', (self.receipt / "journal.jsonl").read_text())
        self.check_boot(self.updated, self.original)
        with self.assertRaisesRegex(ValueError, "mixed"):
            self.run_install()


if __name__ == "__main__":
    unittest.main()
