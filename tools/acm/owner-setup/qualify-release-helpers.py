"""Compare ARM release helpers against the cabinet copies in isolated fixtures."""
import argparse
import csv
from pathlib import Path
import re
import shutil
import struct
import subprocess
import tempfile


def capture(command):
    try:
        subprocess.run(command, check=True, capture_output=True, timeout=0.7)
    except subprocess.TimeoutExpired as error:
        return error.stdout or b""
    raise ValueError("The event logger stopped before the fixture timeout")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ("candidates", "historical", "art", "badges", "events", "clocks"):
        parser.add_argument(name, type=Path)
    args = parser.parse_args()
    emulator = Path(shutil.which("qemu-arm-static"))
    with tempfile.TemporaryDirectory(prefix="helper-comparison-") as folder:
        sandbox = Path(folder)
        shutil.copyfile(emulator, sandbox / "qemu")
        (sandbox / "qemu").chmod(0o755)
        for name in ("compose-icon", "clock-watch", "evlog"):
            for variant, source in (("old", args.historical), ("new", args.candidates)):
                target = sandbox / f"{name}-{variant}"
                shutil.copyfile(source / ("evlog-squashfs" if name == "evlog" and variant == "new" else name), target)
                target.chmod(0o755)

        for lang in range(4):
            for game, badge in (("50", "01"), ("51", "43")):
                args_for_icon = [args.art / str(lang) / f"title_{game}.png",
                                 args.badges / str(lang) / f"title_{badge}.png"]
                outputs = []
                for variant in ("old", "new"):
                    output = sandbox / f"title-{game}-{lang}-{variant}.png"
                    subprocess.run([emulator, sandbox / f"compose-icon-{variant}",
                                    *args_for_icon, output, "3", "2", "40", "40"],
                                   check=True, capture_output=True)
                    outputs.append(output.read_bytes())
                assert outputs[0] == outputs[1], (lang, game)
        print("PASS eight language/title PNG outputs match byte for byte")

        def write_node(name, value):
            path = sandbox / name
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_text(f"{value}\n", encoding="ascii")

        def in_chroot(name, variant, *options):
            return ["chroot", sandbox, "/qemu", f"/{name}-{variant}", *options]

        with args.clocks.open(newline="") as stream:
            measured = next(csv.DictReader(stream))
        cpu = [int(value) for value in measured["cpu0|cpu1|cpu2|cpu3"].split("|")]
        fixtures = [
            ("measured restored clock", cpu, 1200000, 0, 0),
            ("uncapped restored clock", cpu, 1344000, 0, 3),
            ("thermal cap", [1008000] * 4, 1008000, 2, 0),
            ("over thermal cap", cpu, 1200000, 2, 3),
            ("invalid telemetry", cpu, 1200000, 4, 1),
        ]
        write_node("sys/class/thermal/thermal_zone0/temp", measured["temp_millic"])
        write_node("sys/class/regulator/regulator.3/microvolts", 1320000)
        for label, frequencies, limit, cooling, expected in fixtures:
            for index, value in enumerate(frequencies):
                write_node(f"sys/devices/system/cpu/cpu{index}/cpufreq/scaling_cur_freq", value)
            write_node("sys/devices/system/cpu/cpu0/cpufreq/scaling_max_freq", limit)
            write_node("sys/class/thermal/thermal_zone0/cdev0/cur_state", cooling)
            results = [subprocess.run(in_chroot("clock-watch", v, "verify"), capture_output=True, check=False)
                       for v in ("old", "new")]
            normalized = [re.sub(rb"(?m)^\d+\.\d+,", b"<time>,", row.stdout) for row in results]
            assert results[0].returncode == results[1].returncode == expected, label
            assert normalized[0] == normalized[1], label
            print("PASS clock-watch", label, "rc", expected)

        event = sandbox / "dev/input/event0"
        event.parent.mkdir(parents=True)
        rows = [tuple(map(int, line.split())) for line in args.events.read_text().splitlines()
                if line.strip() and not line.startswith("#")]
        # Add press/release markers to exercise the power-only logger explicitly.
        rows.extend([(rows[-1][0] + 1, 116, 1), (rows[-1][0] + 2, 116, 0)])
        event.write_bytes(b"".join(struct.pack("<llHHi", tick // 1000, tick % 1000 * 1000, 1, key, value)
                                  for tick, key, value in rows))
        for options in ((), ("-p",)):
            old = capture(in_chroot("evlog", "old", *options))
            new = capture(in_chroot("evlog", "new", *options))
            old, new = (re.sub(rb"(?m)^\[\s*\d+\.\d+\]", b"[<time>]", log) for log in (old, new))
            assert old == new and old, options
            print("PASS evlog", " ".join(options) or "normal", "rows", len(old.splitlines()))


if __name__ == "__main__":
    main()
