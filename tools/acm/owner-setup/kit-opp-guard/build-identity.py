"""Create the read-only module identity fixture from the matched local kit Image."""
import argparse
import hashlib
from pathlib import Path


BASE = 0xC0008000
TARGETS = (
    0xC0220988,
    0xC0222360,
    0xC021F510,
    0xC022267C,
)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("image", type=Path, help="decompressed persistent kit #31 Image")
    parser.add_argument("header", type=Path)
    args = parser.parse_args()
    data = args.image.read_bytes()
    if hashlib.sha256(data).hexdigest() != "c7037907362f19f245eae11e218e7541d59c4ee502c829aae2d197aa35007568":
        parser.error("unexpected kit #31 Image")
    rows = []
    for address in TARGETS:
        start = address - BASE
        code = data[start:start + 64]
        groups = [", ".join(f"0x{byte:02x}" for byte in code[i:i + 8])
                  for i in range(0, len(code), 8)]
        rows.append(f"    {{ 0x{address:08x}UL, {{\n        " +
                    ",\n        ".join(groups) + "\n    } },")
    with args.header.open("x", encoding="ascii") as header:
        header.write("static const struct {\n"
                     "    unsigned long address;\n"
                     "    unsigned char bytes[64];\n"
                     "} kit_identity[] = {\n" + "\n".join(rows) + "\n};\n")


if __name__ == "__main__":
    main()
