"""Stage the display receipt and a fresh replay marker for the kit retry."""
import argparse
import hashlib
from pathlib import Path


MENU_RECEIPT = r'''
case " $(cat /proc/cmdline) " in
    *" root=/dev/sda1 "*) ;;
    *" partitions="*)
        if [ -r /etc/vf2-opp-mode ]; then
            (
                sleep 2
                boot_id=$(cat /proc/sys/kernel/random/boot_id) || exit 1
                receipt=/tmp/menu-display-$boot_id.log
                {
                    printf 'boot_id=%s\nmenu_pid=%s\nsupervisor_pid=%s\n' "$boot_id" "$menu_pid" "$$"
                    printf 'astromenu PID: %s\n' "$(pidof astromenu)"
                    "$rt/kit-display-receipt"
                    for attr in sys lcd lcdbl; do
                        printf 'display %s:\n' "$attr"
                        cat "/sys/class/disp/disp/attr/$attr" 2>/dev/null || :
                    done
                    printf 'cmdline: '; cat /proc/cmdline
                    printf 'OPP mode: '; cat /etc/vf2-opp-mode
                    printf 'CPU cap kHz: '; cat /sys/devices/system/cpu/cpu0/cpufreq/scaling_max_freq
                    printf 'observed microvolts='; cat /sys/class/regulator/regulator.3/microvolts
                } >"$receipt" 2>&1
                overlay_usb_write log cp "$receipt" "/mnt/vf2/vf2/diag/menu-display-$boot_id.log"
            ) &
        fi
        ;;
esac
'''


def digest(data):
    return hashlib.sha256(data).hexdigest()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ("supervisor", "helper", "output"):
        parser.add_argument(name, type=Path)
    args = parser.parse_args()
    supervisor = args.supervisor.read_bytes()
    helper = args.helper.read_bytes()
    if digest(supervisor) != "2b5ac706bb2552be377198d3962a6215ca3c42aa66d31a54df855140468ffcdf":
        parser.error("unexpected installed supervisor")
    if digest(helper) != "1c0059b8d71ab16e22fb69de3dd2825d3db0b6afd8d08d723d08375326984792":
        parser.error("unexpected display helper")
    anchor = b"\nstart_menu\n\nwhile :; do"
    if supervisor.count(anchor) != 1:
        parser.error("initial menu start anchor is ambiguous")
    updated = supervisor.replace(anchor, b"\nstart_menu\n" + MENU_RECEIPT.encode() + b"\nwhile :; do")
    args.output.mkdir()
    files = {
        "vf2/runtime/vf2-supervisor": (digest(supervisor), updated),
        "vf2/runtime/kit-display-receipt": ("-", helper),
        "vf2/diag/run-dural-once": ("-", b""),
    }
    with (args.output / "stick-update-manifest.tsv").open("x", encoding="utf-8") as manifest:
        manifest.write("path\told_sha256\tnew_sha256\n")
        for name, (old, data) in files.items():
            target = args.output / "stick-update" / name
            target.parent.mkdir(parents=True, exist_ok=True)
            target.write_bytes(data)
            if name.startswith("vf2/runtime/"):
                target.chmod(0o755)
            manifest.write(f"{name}\t{old}\t{digest(data)}\n")


if __name__ == "__main__":
    main()
