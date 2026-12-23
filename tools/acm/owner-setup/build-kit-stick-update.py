"""Build a staged stick update against the hashes recorded in STICK-PROVENANCE."""
import argparse
import hashlib
import shutil
import subprocess
import tempfile
from pathlib import Path


OLD = {
    "boot/batocera": "0fffca160f33f38b1d715c433d3d00916e589859ae25a3d786582e25288ab09c",
    "vf2/runtime/run-overlay-game": "83af35227ec40d6b0a9a09a3c322e886fecb215ba28a8606163a972ea09101ca",
    "vf2/runtime/kit_opp_actuator.ko": "-",
}
INIT = "f6ee961632dcb29fd3405790dbbb63ee32b388770706ffaa5ce06e58b56488d8"
MODULE = "e6434de399b27af773b542a9000c983beb27550d1534c09a9a5cfa9456f2a700"
INSTALLED_DIAGNOSTIC = {
    "boot/batocera": "b6c03b8169bb27b84d03c6989c22ffaccce5422cf50f0d1ff13a166ea197c536",
    "vf2/runtime/run-overlay-game": "95b340f8be0806de500ed21cf82d120a11614da12e6c9945e5e591ff7eff2ef1",
    "vf2/runtime/kit_opp_actuator.ko": "0a28ccba17f5a446caf94f825748e57fa948216b2a6fa3d6b05b87816b652bf3",
}


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def require_hash(path, expected):
    if digest(path) != expected:
        raise ValueError(f"unexpected archived or module input: {path}")


def replace_once(text, original, replacement):
    if text.count(original) != 1:
        raise ValueError(f"expected a unique source anchor: {original!r}")
    return text.replace(original, replacement)


def patch_init(text):
    text = replace_once(text, "boot_mode=$(choose_boot_mode)", r"""boot_mode=$(choose_boot_mode)
. /opt/vf2/kit-opp-early.sh
opp_module=/boot/vf2/runtime/kit_opp_actuator.ko
KIT_OPP_CAP=1344000
opp_nandc=
read -r opp_cmdline </proc/cmdline || opp_cmdline=
# The reviewed kit FEL loader omits root=/dev/sda1. Its live NANDC
# can still contain R1b, so check the boot route before hashing the partition.
case " $opp_cmdline " in
    *" root=/dev/sda1 "*)
        opp_nandc=$("$BB" sha256sum /dev/nandc) || opp_nandc=
        opp_nandc=${opp_nandc%% *} ;;
esac
if [ "$opp_nandc" = 01f2ab79bf7dac48c118de90b2cba62ffcc6aa81d61616a9d0c34fbfb355d877 ]; then
    # R1b already committed its table at probe. The kit-only module must refuse.
    KIT_OPP_MODE=r1b
    if "$BB" insmod "$opp_module"; then
        echo 'VF2: unexpected kit module acceptance on R1b; check the observed rail'
    else
        echo 'VF2: R1b probe-time 1400 mV table retained'
    fi
else
    if ! kit_opp_prepare "$opp_module" "$BB" /boot/vf2/diag/skip-opp-module; then
        echo 'VF2: kit OPP setup incomplete; requesting the kit frequency cap'
    fi
    for cpu in 0 1 2 3; do
        opp_policy=/sys/devices/system/cpu/cpu$cpu/cpufreq
        [ -e "$opp_policy/scaling_max_freq" ] || continue
        printf '%s\n' 1344000 >"$opp_policy/scaling_max_freq"
        printf '%s\n' performance >"$opp_policy/scaling_governor"
    done
fi""")
    text = replace_once(text, "    # Flush here, while /proc", r"""    printf '%s\n' "$KIT_OPP_CAP" >/newroot/etc/vf2-opp-cap ||
        fail "cannot publish operating-point cap"
    printf '%s\n' "$KIT_OPP_MODE" >/newroot/etc/vf2-opp-mode ||
        fail "cannot publish operating-point mode"
    # Flush here, while /proc""")
    return replace_once(text, "echo 1344000 >/sys/devices/", "echo \"$KIT_OPP_CAP\" >/sys/devices/")


def patch_launcher(text):
    text = replace_once(text, '. "$base/overlay-games.sh"', """. "$base/overlay-games.sh"
opp_cap=1344000
if [ -r /etc/vf2-opp-cap ]; then
    read -r opp_cap </etc/vf2-opp-cap || exit 68
fi
case "$opp_cap" in
    1200000|1344000) ;;
    *) exit 68 ;;
esac""")
    text = replace_once(text, '"$job/pid" 0 1344000 -1 -1 &', '"$job/pid" 0 "$opp_cap" -1 -1 &')
    text = replace_once(
        text,
        """    if "$bb" grep -q ',active,[0-9]*,1344000,1344000,1344000,1344000,1344000,[^,]*,0$' "$job/thermal" 2>/dev/null; then active=1; break; fi""",
        """    if active=$("$bb" grep -m 1 ",active,[0-9]*,$opp_cap,$opp_cap,$opp_cap,$opp_cap,$opp_cap,[^,]*,0$" "$job/thermal" 2>/dev/null); then break; fi""")
    text = replace_once(text, '[ -n "$active" ] || exit 68', r"""[ -n "$active" ] || exit 68
opp_uv=${active%,*}
opp_uv=${opp_uv##*,}
receipt="$overlay_name clock cap: $opp_cap kHz; observed microvolts=${opp_uv:-unavailable}"
receipt_name=vf2-opp.log
if [ "$opp_cap" = 1200000 ]; then
    receipt="$receipt; stock-clock fallback (VF2 uses adaptive frame skip)"
    receipt_name=vf2-opp-fallback.log
fi
printf '%s\n' "$receipt" >&2
printf '%s\n' "$receipt" >"$job/opp-receipt"
if [ -n "$(overlay_usb_device)" ]; then
    overlay_usb_write log "$bb" cp "$job/opp-receipt" "/mnt/vf2/$receipt_name" ||
        printf '%s\n' 'Could not flush operating-point receipt' >&2
fi""")
    return replace_once(text, '    export VF2_STOCK_HOST=1', """    if [ "$opp_cap" = 1200000 ]; then export VF2_FRAMESKIP=1; fi
    export VF2_STOCK_HOST=1""")


def add_receipt_mode(text):
    return replace_once(text, "receipt_name=vf2-opp.log", """if [ -r /etc/vf2-opp-mode ]; then
    read -r opp_mode </etc/vf2-opp-mode || opp_mode=unknown
    receipt="$receipt; mode=$opp_mode"
    case "$opp_mode" in
        kit-stock|kit-stock-control)
            receipt="$receipt; 1344 MHz at kit 1.46 V (module not applied)" ;;
    esac
fi
receipt_name=vf2-opp.log""")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ("squashfs", "launcher", "actuator", "output"):
        parser.add_argument(name, type=Path)
    parser.add_argument("--installed-diagnostic-launcher", type=Path)
    args = parser.parse_args()
    try:
        require_hash(args.squashfs, OLD["boot/batocera"])
        require_hash(args.launcher, OLD["vf2/runtime/run-overlay-game"])
        require_hash(args.actuator, MODULE)
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary) / "root"
            subprocess.run(["unsquashfs", "-processors", "1", "-d", str(root), str(args.squashfs)], check=True)
            init = root / "sbin/init"
            require_hash(init, INIT)
            init.write_text(patch_init(init.read_text(encoding="utf-8")), encoding="utf-8")
            shutil.copyfile(Path(__file__).with_name("kit-opp-early.sh"), root / "opt/vf2/kit-opp-early.sh")
            old = OLD
            if args.installed_diagnostic_launcher:
                require_hash(args.installed_diagnostic_launcher,
                             INSTALLED_DIAGNOSTIC["vf2/runtime/run-overlay-game"])
                launcher = args.installed_diagnostic_launcher.read_text(encoding="utf-8")
                old = INSTALLED_DIAGNOSTIC
            else:
                launcher = patch_launcher(args.launcher.read_text(encoding="utf-8"))
            launcher = add_receipt_mode(launcher)
            args.output.mkdir()
            update = args.output / "stick-update"
            (update / "boot").mkdir(parents=True)
            (update / "vf2/runtime").mkdir(parents=True)
            subprocess.run(["mksquashfs", str(root), str(update / "boot/batocera"),
                            "-comp", "xz", "-b", "131072", "-all-root", "-processors", "1",
                            "-mkfs-time", "0", "-all-time", "0", "-no-progress"], check=True)
            target = update / "vf2/runtime/run-overlay-game"
            target.write_text(launcher, encoding="utf-8")
            target.chmod(0o755)
            shutil.copyfile(args.actuator, update / "vf2/runtime/kit_opp_actuator.ko")
            with (args.output / "stick-update-manifest.tsv").open("x", encoding="utf-8") as manifest:
                manifest.write("path\tarchived_old_sha256\tnew_sha256\n")
                for name, expected in old.items():
                    manifest.write(f"{name}\t{expected}\t{digest(update / name)}\n")
    except (OSError, ValueError, subprocess.CalledProcessError) as error:
        parser.exit(1, f"{error}\n")


if __name__ == "__main__":
    main()
