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
MODULE = "0a28ccba17f5a446caf94f825748e57fa948216b2a6fa3d6b05b87816b652bf3"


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
if "$BB" dmesg | "$BB" grep -Fq 'ARISC: 1344 MHz DVFS voltage overridden from 1460 to 1400 mV'; then
    # R1b already committed its table at probe. The kit-only module must refuse.
    if "$BB" insmod "$opp_module"; then
        echo 'VF2: unexpected kit module acceptance on R1b; retaining stock cap'
        KIT_OPP_CAP=1200000
    else
        KIT_OPP_CAP=1344000
        echo 'VF2: R1b probe-time 1400 mV table retained'
    fi
else
    KIT_OPP_CAP=1200000
    if ! kit_opp_prepare "$opp_module" "$BB"; then
        echo 'VF2: kit OPP setup failed; retaining 1200 MHz'
    fi
    for cpu in 0 1 2 3; do
        opp_policy=/sys/devices/system/cpu/cpu$cpu/cpufreq
        [ -e "$opp_policy/scaling_max_freq" ] || continue
        printf '%s\n' 1200000 >"$opp_policy/scaling_max_freq"
        printf '%s\n' performance >"$opp_policy/scaling_governor"
    done
fi""")
    text = replace_once(text, "    # Flush here, while /proc", r"""    printf '%s\n' "$KIT_OPP_CAP" >/newroot/etc/vf2-opp-cap ||
        fail "cannot publish operating-point cap"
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


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ("squashfs", "launcher", "actuator", "output"):
        parser.add_argument(name, type=Path)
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
            launcher = patch_launcher(args.launcher.read_text(encoding="utf-8"))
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
                for name, old in OLD.items():
                    manifest.write(f"{name}\t{old}\t{digest(update / name)}\n")
    except (OSError, ValueError, subprocess.CalledProcessError) as error:
        parser.exit(1, f"{error}\n")


if __name__ == "__main__":
    main()
