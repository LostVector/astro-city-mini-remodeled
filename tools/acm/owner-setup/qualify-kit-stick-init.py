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
        for case, expected in (("r1b", "1344000"), ("ack", "1344000"),
                               ("missing-rail", "1344000"), ("timeout", "1200000")):
            sandbox = work / case
            policy = sandbox / "cpu0/cpufreq"
            policy.mkdir(parents=True)
            if case != "missing-rail":
                (sandbox / "rail").write_text("1250000\n")
            (sandbox / "module").touch()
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
            test_branch = test_branch.replace("/sys/devices/system/cpu", str(sandbox))
            wrapper = r"""
fake_bb() {
    case "$1" in
        dmesg)
            if [ "$CASE" = r1b ]; then
                echo 'ARISC: 1344 MHz DVFS voltage overridden from 1460 to 1400 mV'
            fi ;;
        insmod)
            echo insmod >>"$ARTIFACTS/events"
            if [ "$CASE" = r1b ]; then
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
            if [ "$CASE" != timeout ]; then echo 1; else echo 2; fi >"$ARTIFACTS/result" ;;
        grep) shift; /bin/grep "$@" ;;
        *) return 1 ;;
    esac
}
BB=fake_bb
"""
            script = sandbox / "fixture"
            script.write_text(f"CASE={case}\nARTIFACTS={sandbox}\n" + wrapper + test_branch +
                              '\nprintf "%s\\n" "$KIT_OPP_CAP" >"$ARTIFACTS/cap"\n')
            subprocess.run(["qemu-arm-static", "-L", str(root), str(root / "bin/busybox"),
                            "sh", str(script)], check=True)
            if ((sandbox / "cap").read_text().strip() != expected or
                    (sandbox / "events").read_text() != "insmod\n" or
                    (policy / "scaling_min_freq").read_text().strip() != "120000"):
                raise ValueError(f"unexpected cap or initialization sequence in {case}")
            print(f"{case}: selected {expected} kHz")


if __name__ == "__main__":
    main()
