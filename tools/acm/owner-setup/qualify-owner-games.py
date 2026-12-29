"""Verify the release linker and reproduce both games without a build cache."""
import argparse
from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory

from owner_games import GAME_SHA, digest, owner_build_inputs, prepare_games, verify

LINKER_SHA = "1e8b624b9fc516bc0705c8d532318b5a2b54f4eb379113334ddb84c5442df448"
TARGET = "arm-linux-gnueabihf"


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ("setup", "archive", "vf2", "daytona"):
        parser.add_argument(name, type=lambda path: Path(path).resolve(strict=True))
    args = parser.parse_args()
    toolchain = owner_build_inputs(args.setup) / "toolchain"
    for directory, name in ((toolchain / "bin", f"{TARGET}-ld"), (toolchain / TARGET / "bin", "ld")):
        for suffix in (".exe", ".bfd.exe"):
            verify(directory / (name + suffix), LINKER_SHA, "Qualified Windows ARM linker")

    generator = Path(__file__).resolve().parent.parent / "generate-tgp.py"

    def generate(source, output):
        subprocess.run([sys.executable, str(generator), str(source), str(output)], check=True)

    with TemporaryDirectory(prefix="owner-proof-") as cache:
        roms = {title: getattr(args, title) for title in GAME_SHA}
        games = prepare_games(args.setup, roms, Path(cache), generate, archive=args.archive)
        for title, binary in games.items():
            print(f"{title} {digest(binary)}")


if __name__ == "__main__":
    main()
