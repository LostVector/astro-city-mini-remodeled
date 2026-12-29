"""Exercise pooled archives with synthetic ROM members and no copyright assets."""
import hashlib
from pathlib import Path
import tempfile
import unittest
import zipfile
import zlib

from setup_image import normalize_roms


class TestROMPool(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.root = Path(folder.name)
        self.members = {name: f"synthetic {name}".encode() for name in (
            "program-a.bin", "program-b.bin", "board.bin", "epr-14869c.25", "track.bin",
        )}
        self.records = [
            {"name": name, "size": len(data), "crc32": f"{zlib.crc32(data):08x}",
             "sha256": hashlib.sha256(data).hexdigest()}
            for name, data in self.members.items()
        ]
        self.requirement = {"program": ["program-a.bin", "program-b.bin"], "io": "epr-14869c.25", "io_device": "model1io"}

    def zip(self, name, members):
        path = self.root / name
        with zipfile.ZipFile(path, "w") as output:
            for member, data in members.items():
                output.writestr(member, data)
        return path

    def normalize(self, paths):
        output = self.root / "normalized.zip"
        count = normalize_roms(paths, self.records, output, parent="daytona", requirement=self.requirement)
        with zipfile.ZipFile(output) as archive:
            self.assertEqual({name: archive.read(name) for name in archive.namelist()}, self.members)
        return count

    def test_non_merged(self):
        self.assertEqual(self.normalize([self.zip("custom-name.zip", self.members)]), 1)

    def test_split_with_parent_and_unrelated_archive(self):
        subset = {k: self.members[k] for k in self.requirement["program"]}
        other = self.zip("unrelated.zip", {"readme.txt": b"not a game"})
        parent = self.zip("daytona.zip", {k: v for k, v in self.members.items() if k not in subset})
        self.assertEqual(self.normalize([other, parent, self.zip("revision.zip", subset)]), 2)

    def test_merged(self):
        prefixed = {f"clone/{k}": v for k, v in self.members.items()}
        prefixed["other.bin"] = b"extra"
        self.assertEqual(self.normalize([self.zip("merged.zip", prefixed)]), 1)

    def test_wrong_revision(self):
        wrong = self.members | {k: b"wrong" for k in self.requirement["program"]}
        with self.assertRaisesRegex(ValueError, r"another revision \(3 of 5 files match\)"):
            self.normalize([self.zip("revision.zip", wrong)])

    def test_daytona_split_with_model1io_device(self):
        io = self.requirement["io"]
        game = self.zip("daytona.zip", {k: v for k, v in self.members.items() if k != io})
        device = self.zip("model1io.zip", {io: self.members[io], "epr-14869b.25": b"older option"})
        self.assertEqual(self.normalize([game, device]), 2)

    def test_missing_io(self):
        partial = {k: v for k, v in self.members.items() if k != self.requirement["io"]}
        with self.assertRaisesRegex(ValueError, r"Missing epr-14869c\.25 from MAME's model1io device. Add model1io\.zip"):
            self.normalize([self.zip("daytona.zip", partial)])

    def test_corrupt_member_and_valid_duplicate(self):
        path = self.zip("damaged.zip", self.members)
        raw = path.read_bytes()
        raw = raw.replace(self.members["board.bin"], b"!" + self.members["board.bin"][1:], 1)
        path.write_bytes(raw)
        with self.assertRaisesRegex(ValueError, "Damaged or unreadable file: board.bin"):
            self.normalize([path])
        self.assertEqual(self.normalize([path, self.zip("good.zip", {"board.bin": self.members["board.bin"]})]), 2)

    def test_unrelated_and_missing_parent(self):
        other = self.zip("unrelated.zip", {"readme.txt": b"not a game"})
        with self.assertRaisesRegex(ValueError, "No matching files"):
            self.normalize([other])
        clone = self.zip("clone.zip", {"program-a.bin": self.members["program-a.bin"]})
        with self.assertRaisesRegex(ValueError, r"Missing 4 of 5 files: .*daytona\.zip parent"):
            self.normalize([other, clone])


if __name__ == "__main__":
    unittest.main()