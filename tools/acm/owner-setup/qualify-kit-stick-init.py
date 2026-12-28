"""Exercise the extracted stick PID 1 operating-point branch in ARM BusyBox."""
import argparse
import subprocess
import tempfile
from pathlib import Path


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("squashfs_root", type=Path)
    args = parser.parse_args()
    root = args.squashfs_root.resolve()
    init = (root / "sbin/init").read_text()
    start = init.index(". /opt/vf2/kit-opp-early.sh")
    end = init.index("\n# First stick write", start)
    branch = init[start:end]
    hook = (root / "opt/vf2/kit-opp-early.sh").read_text()
    with tempfile.TemporaryDirectory() as temporary:
        work = Path(temporary)
        for case, expected_mode in (("r1b-no-dmesg", "r1b"), ("ack", "kit-module"),
                                    ("missing-rail", "kit-module"), ("timeout", "kit-stock"),
                                    ("refused", "kit-stock"), ("missing-module", "kit-stock"),
                                    ("control", "kit-stock-control")):
            sandbox = work / case
            policy = sandbox / "cpu0/cpufreq"
            policy.mkdir(parents=True)
            (sandbox / "cmdline").write_text(
                "ramfs rdinit=/init root=/dev/sda1\n" if case == "r1b-no-dmesg"
                else "ramfs rdinit=/init\n")
            if case != "missing-rail":
                (sandbox / "rail").write_text("1250000\n")
            if case != "missing-module":
                (sandbox / "module").touch()
            if case == "control":
                (sandbox / "no-module").touch()
            for name, value in {
                "scaling_cur_freq": "1200000",
                "scaling_governor": "performance",
                "scaling_min_freq": "120000",
                "scaling_max_freq": "1200000",
                "scaling_setspeed": "",
            }.items():
                (policy / name).write_text(value + "\n")
            test_hook = hook.replace('[ "$$" -eq 1 ]', '[ "$CASE" != "" ]')
            test_hook = test_hook.replace("/sys/devices/system/cpu", str(sandbox))
            test_hook = test_hook.replace("/sys/module/kit_opp_actuator/parameters/result", str(sandbox / "result"))
            test_hook = test_hook.replace("/sys/class/regulator/regulator.3/microvolts", str(sandbox / "rail"))
            (sandbox / "hook").write_text(test_hook)
            test_branch = branch.replace("/opt/vf2/kit-opp-early.sh", str(sandbox / "hook"))
            test_branch = test_branch.replace("/boot/vf2/runtime/kit_opp_actuator.ko", str(sandbox / "module"))
            test_branch = test_branch.replace("/boot/vf2/diag/skip-opp-module", str(sandbox / "no-module"))
            test_branch = test_branch.replace("/sys/devices/system/cpu", str(sandbox))
            test_branch = test_branch.replace("/proc/cmdline", str(sandbox / "cmdline"))
            wrapper = r"""
fake_bb() {
    case "$1" in
        dmesg) return 1 ;;
        sha256sum)
            echo '01f2ab79bf7dac48c118de90b2cba62ffcc6aa81d61616a9d0c34fbfb355d877  /dev/nandc' ;;
        insmod)
            echo insmod >>"$ARTIFACTS/events"
            if [ "$CASE" = r1b-no-dmesg ]; then
                read -r governor <"$ARTIFACTS/cpu0/cpufreq/scaling_governor"
                [ "$governor" = performance ] || echo errored >>"$ARTIFACTS/events"
                return 1
            fi
            for f in min max; do
                read -r frequency <"$ARTIFACTS/cpu0/cpufreq/scaling_${f}_freq"
                [ "$frequency" = 1200000 ] || echo errored >>"$ARTIFACTS/events"
            done
            read -r governor <"$ARTIFACTS/cpu0/cpufreq/scaling_governor"
            [ "$governor" = userspace ] || echo errored >>"$ARTIFACTS/events"
            if [ "$CASE" = refused ]; then return 1; fi
            if [ "$CASE" != timeout ]; then echo 1; else echo 2; fi >"$ARTIFACTS/result" ;;
        grep) shift; /bin/grep "$@" ;;
        *) return 1 ;;
    esac
}
BB=fake_bb
"""
            script = sandbox / "fixture"
            script.write_text(f"CASE={case}\nARTIFACTS={sandbox}\n" + wrapper + test_branch +
                              '\nprintf "%s %s\\n" "$KIT_OPP_CAP" "$KIT_OPP_MODE" >"$ARTIFACTS/cap"\n')
            subprocess.run(["qemu-arm-static", "-L", str(root), str(root / "bin/busybox"),
                            "sh", str(script)], check=True)
            events = sandbox / "events"
            expected_events = "" if case in ("control", "missing-module") else "insmod\n"
            expected_max = "1200000" if case == "r1b-no-dmesg" else "1344000"
            if ((sandbox / "cap").read_text().strip() != f"1344000 {expected_mode}" or
                    (events.read_text() if events.exists() else "") != expected_events or
                    (policy / "scaling_max_freq").read_text().strip() != expected_max or
                    (policy / "scaling_min_freq").read_text().strip() != "120000"):
                raise ValueError(f"unexpected cap or initialization sequence in {case}")
            print(f"{case}: selected 1344000 kHz, mode {expected_mode}")


if __name__ == "__main__":
    main()
