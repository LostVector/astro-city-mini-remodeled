"""Regenerate the accepted Daytona atlas bank from local R165 key captures."""
import argparse
from collections import Counter
import hashlib
from pathlib import Path


COURSES = ("beginner", "expert", "intermediate")
BANK_SHA = "0f313cc39f3f22d0ad8bf81079d6541d266ba1c9994c05adbe8f7c7c69c74d70"
TRAINING = (1, 3, 2)


def keys(path):
    header, *body = path.read_text(encoding="ascii").splitlines()
    if header != "VF2_ATLAS_LAYOUT_V1 0":
        raise ValueError(f"Unexpected capture header in {path}")
    return {int(line.split()[0], 16) for line in body}


def area(key):
    return ((key >> 21) & 4095) * ((key >> 33) & 4095)


def build(folder):
    attract = keys(folder / "common-attract.keys")
    lines = []
    for course, count in zip(COURSES, TRAINING):
        sessions = [keys(folder / f"{course}-train{number}.keys") for number in range(1, count + 1)]
        tally = Counter(key for session in [*sessions, attract] for key in session
                        if key >> 50 == 0 and area(key))
        ranked = sorted(tally, key=lambda key: (-tally[key], -area(key), key))
        lines.extend([str(len(ranked)), *(f"{key:016x}" for key in ranked)])
    bank = ("\n".join(lines) + "\n").encode("ascii")
    if hashlib.sha256(bank).hexdigest() != BANK_SHA:
        raise ValueError("The local captures did not reproduce the accepted bank")
    return bank


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("captures", type=Path)
    parser.add_argument("output", type=Path)
    args = parser.parse_args()
    bank = build(args.captures)
    with args.output.open("xb") as stream:
        stream.write(bank)
    print(f"{BANK_SHA}  {args.output}")


if __name__ == "__main__":
    main()
