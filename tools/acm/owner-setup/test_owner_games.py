"""Mock the Setup owner build and check the cache and pin gates."""
from hashlib import sha256
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

import owner_games


class OwnerBuildTest(unittest.TestCase):
    def test_build_cache_and_pin_gate(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            bundle = root / "owner-build"
            (bundle / "vf2/src").mkdir(parents=True)
            (bundle / "manifest.json").write_text('{"vf2":{"compile":[],"link":[]}}')
            rom = root / "vf2.zip"
            rom.write_bytes(b"mock ROM")
            cache = root / "cache"
            runtime = root / "runtime"
            runtime.mkdir()
            builds = []

            def command(executable, args, work, *, env=None):
                if executable.name == "owner-tgp-bootstrap.exe":
                    builds.append(rom.read_bytes())
                    (work / "uploaded.bin").write_bytes(b"mock microcode")
                elif executable.name.endswith("-strip.exe"):
                    binary = b"wrong" if len(builds) > 1 else b"mock game"
                    (work / "game").write_bytes(binary)

            def generate(source, target):
                target.write_text("mock generated source")

            frontend = sha256(b"mock game").hexdigest()
            microcode = sha256(b"mock microcode").hexdigest()
            with patch.dict(owner_games.GAME_SHA, {"vf2": frontend}, clear=True), \
                    patch.dict(owner_games.MICROCODE_SHA, {"vf2": microcode}, clear=True), \
                    patch.object(owner_games, "firmware_inputs", return_value={}), \
                    patch.object(owner_games, "run", side_effect=command):
                paths = owner_games.prepare_games(root, {"vf2": rom}, cache, generate)
                self.assertEqual(owner_games.prepare_games(root, {"vf2": rom}, cache, generate), paths)
                self.assertEqual(builds, [b"mock ROM"])
                owner_games.stage_games(paths, runtime)
                self.assertEqual((runtime / "vf2-acm").read_bytes(), b"mock game")
                rom.write_bytes(b"changed mock ROM")
                with self.assertRaisesRegex(ValueError, "before writing the stick"):
                    owner_games.prepare_games(root, {"vf2": rom}, cache, generate)
                self.assertEqual(len(list(cache.iterdir())), 1)


if __name__ == "__main__":
    unittest.main()
