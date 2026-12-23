"""Check a kit Dural receipt against absolute targets and report the R1b reference."""
import argparse
import csv
import math
from pathlib import Path
import re
import statistics


NAND = {
    "/dev/nandb": "b5700e2924a09cf59dc1d46055523807b8aeefacc39df6ee205a9f7d9c08a6bf",
    "/dev/nandc": "01f2ab79bf7dac48c118de90b2cba62ffcc6aa81d61616a9d0c34fbfb355d877",
}
HASHES = ("Core state hash: 2b4633563b456392", "Geometry state hash: 1b3c96d1de24807d")
ISSUE_MAX_MS = 17.41  # Operational bound for the requested approximately 17.39 ms.


def read(path):
    return path.read_text(encoding="utf-8", errors="replace").strip()


def timing(rows, column):
    times = [int(row[column]) for row in rows]
    if any(t <= 0 for t in times) or any(b <= a for a, b in zip(times, times[1:])):
        raise ValueError(f"missing or non-monotonic {column} timestamps")
    intervals = sorted((b - a) / 1e6 for a, b in zip(times, times[1:]))
    return (statistics.mean(intervals), statistics.median(intervals),
            intervals[math.ceil(.95 * len(intervals)) - 1],
            intervals[math.ceil(.99 * len(intervals)) - 1],
            max(intervals), sum(i > 19.39 for i in intervals))


def inspect(root, label):
    failures = []
    def require(condition, message):
        if not condition:
            failures.append(message)

    for n in (1, 2):
        observed = {name: digest for digest, name in
                    (line.split() for line in read(root / f"nand-{n}.sha256").splitlines())}
        require(observed == NAND, f"NAND hash pass {n} differs")
    require(read(root / "opp-cap.txt") == "1344000", "boot cap differs")
    for n in (1, 2):
        replay = root / f"replay-{n}"
        with (replay / "frames.csv").open() as source:
            rows = list(csv.DictReader(source))
        require([int(row["frame"]) for row in rows] == list(range(2104, 2370)),
                f"replay {n}: trace window differs")
        for column in ("swap_start_ns", "swap_end_ns"):
            mean, median, p95, p99, maximum, long = timing(rows[15:], column)
            print(f"{label} {n} {column:13} {mean:7.3f} {median:7.3f} "
                  f"{p95:7.3f} {p99:7.3f} {maximum:7.3f} {long:3}")
            if column == "swap_start_ns":
                require(max(p95, p99) <= ISSUE_MAX_MS and long <= 1,
                        f"replay {n}: present-issue pacing target missed")
        require(read(replay / "exit-status") == "0" and
                read(replay / "guard/exit") == "normal-exit 0", f"replay {n}: abnormal exit")
        summary = read(replay / "game-summary.txt").splitlines()
        require(all(h in summary for h in HASHES), f"replay {n}: state or geometry differs")
        thermal = [line.split(",") for line in read(replay / "guard/thermal").splitlines()
                   if ",active," in line and len(line.split(",")) == 10]
        require(bool(thermal) and all(row[3:8] == ["1344000"] * 5 and row[9] == "0"
                                      for row in thermal), f"replay {n}: frequency/cooling mismatch")
        receipt = read(replay / "guard/opp-receipt")
        require(bool(re.search(r"observed microvolts=\d+", receipt)) and "mode=" in receipt,
                f"replay {n}: module mode or observed regulator reading absent")
        print(f"  {label} {n} {receipt}")
    return failures


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("results", type=Path)
    parser.add_argument("--baseline", required=True, type=Path)
    args = parser.parse_args()
    print("Arm run metric           mean     p50     p95     p99     max  >19.39 ms")
    try:
        inspect(args.baseline, "R1b")
        failures = inspect(args.results, "kit")
    except (OSError, ValueError, KeyError) as error:
        failures = [str(error)]
    print("FAIL" if failures else "PASS")
    for failure in failures:
        print(f"  {failure}")
    return int(bool(failures))


if __name__ == "__main__":
    raise SystemExit(main())
