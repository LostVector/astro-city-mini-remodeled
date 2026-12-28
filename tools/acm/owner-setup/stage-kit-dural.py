"""Stage the one-shot replay files against the installed telemetry payload."""
import argparse
import hashlib
from pathlib import Path


OLD_LAUNCHER = "d37402d4709e65fdc62fbc80c79ca762b3731ba1040b461355abbfa37621883f"
OLD_SUPERVISOR = "40b6ab2ddb297c3bc0c02d4044143558f3c246273657cc99dbc1cec04dd1033f"
CHECKPOINT = "1dbd263b6ad16d24039bf2bbc41f3f8f32889777791de55b8d2fdf6ea47e452c"
SCRIPT = "5f45e7bd6836d04ffbb3c58e7fc65741f0dedee5f98a554c8f7e1a89ed4ed592"


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def anchored(text, source, output):
    if text.count(source) != 1:
        raise ValueError(f"unexpected source anchor: {source}")
    return text.replace(source, output)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    for key in ("launcher", "supervisor", "bootstatus", "checkpoint", "script", "output"):
        parser.add_argument(key, type=Path)
    args = parser.parse_args()
    for path, expected in ((args.launcher, OLD_LAUNCHER), (args.supervisor, OLD_SUPERVISOR),
                           (args.checkpoint, CHECKPOINT), (args.script, SCRIPT)):
        if digest(path) != expected:
            parser.error(f"unexpected input {path}")
    if args.bootstatus.read_bytes()[:6] != b"\x7fELF\x01\x01" or args.bootstatus.read_bytes()[18:20] != b"\x28\0":
        parser.error("bootstatus must be ARM ELF")
    launcher = args.launcher.read_text(encoding="utf-8")
    launcher = anchored(launcher, '        "$bb" rm -f "$job/thermal"',
                        '''        if [ -n "${ACM_OVERLAY_DIAG_RECEIPTS:-}" ]; then
            for receipt in thermal opp-receipt mbus.log lcd.log audio.log exit; do
                if [ -f "$job/$receipt" ]; then
                    "$bb" cp "$job/$receipt" "$ACM_OVERLAY_DIAG_RECEIPTS/$receipt" ||
                        cleanup_failure diag-receipt "$?"
                fi
            done
        fi
        "$bb" rm -f "$job/opp-receipt" "$job/thermal"''')
    supervisor = args.supervisor.read_text(encoding="utf-8")
    supervisor = anchored(supervisor, "\nstart_menu\n\nwhile :; do",
                          '''
if [ -r "$rt/kit-dural-once" ]; then
    /bin/sh "$rt/kit-dural-once" || say "one-shot Dural diagnostic returned failure; continuing to menu"
fi
start_menu

while :; do''')
    args.output.mkdir()
    update = args.output / "stick-update"
    paths = {
        "vf2/runtime/run-overlay-game": (OLD_LAUNCHER, launcher.encode()),
        "vf2/runtime/vf2-supervisor": (OLD_SUPERVISOR, supervisor.encode()),
        "vf2/runtime/kit-dural-once": ("-", Path(__file__).with_name("kit-dural-once.sh").read_bytes()),
        "vf2/runtime/kit-diag-status": ("-", args.bootstatus.read_bytes()),
        "vf2/diag/dural.checkpoint": ("-", args.checkpoint.read_bytes()),
        "vf2/diag/dural.script": ("-", args.script.read_bytes()),
    }
    with (args.output / "stick-update-manifest.tsv").open("x", encoding="utf-8") as manifest:
        manifest.write("path\told_sha256\tnew_sha256\n")
        for name, (old, data) in paths.items():
            target = update / name
            target.parent.mkdir(parents=True, exist_ok=True)
            target.write_bytes(data)
            if name.startswith("vf2/runtime/"):
                target.chmod(0o755)
            manifest.write(f"{name}\t{old}\t{digest(target)}\n")


if __name__ == "__main__":
    main()
