"""Run the staged one-shot and supervisor handoff in ARM BusyBox."""
import argparse
import os
import shutil
import subprocess
import tempfile
from pathlib import Path


def executable(path, body):
    path.write_text("#!/bin/sh\n" + body, encoding="utf-8")
    path.chmod(0o755)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("squashfs_root", type=Path)
    parser.add_argument("staged_runtime", type=Path)
    args = parser.parse_args()
    root = args.squashfs_root.resolve()
    supervisor = (args.staged_runtime / "vf2-supervisor").read_text()
    start = supervisor.index('if [ -r "$rt/kit-dural-once" ]')
    stop = supervisor.index("\nwhile :; do", start)
    handoff = supervisor[start:stop]
    handoff = handoff.replace('/bin/sh "$rt/kit-dural-once"',
                              '"$ARM_EMULATOR" -L "$ARM_ROOT" "$ARM_ROOT/bin/busybox" sh "$rt/kit-dural-once"')
    with tempfile.TemporaryDirectory() as temporary:
        for mode in ("ok", "failed"):
            sandbox = Path(temporary) / mode
            runtime = sandbox / "runtime"
            runtime.mkdir(parents=True)
            diag = sandbox / "stick/vf2/diag"
            diag.mkdir(parents=True)
            roms = sandbox / "stick/roms"
            roms.mkdir()
            for path in (diag / "run-dural-once", diag / "dural.checkpoint",
                         diag / "dural.script", roms / "vf2.zip"):
                path.touch()
            shutil.copy2(args.staged_runtime / "kit-dural-once", runtime)
            executable(runtime / "overlay-games.sh", '''
overlay_usb_is_ro() { test ! -e "$TEST_ROOT/rw"; }
overlay_usb_write() {
    shift
    touch "$TEST_ROOT/rw"
    "$@"
    rc=$?
    rm -f "$TEST_ROOT/rw"
    return "$rc"
}
''')
            executable(runtime / "kit-diag-status", 'echo screen >>"$TEST_ROOT/events"\n')
            executable(runtime / "run-overlay-game", r'''
test "$1" = VF2 && test ! -e "$TEST_ROOT/rw" || exit 99
test "$ACM_OVERLAY_ROMS" = "$ACM_DIAG_STICK/roms" || exit 99
for arg do [ "$arg" != --release-rom ] || exit 99; done
echo replay >>"$TEST_ROOT/events"
printf '1400000\n' >"$ACM_OVERLAY_DIAG_RECEIPTS/thermal"
printf 'observed microvolts=1400000\n' >"$ACM_OVERLAY_DIAG_RECEIPTS/opp-receipt"
if [ "$TEST_MODE" = failed ] && [ "$(grep -c replay "$TEST_ROOT/events")" = 1 ]; then
    echo 'fixture error'
    exit 73
fi
awk 'BEGIN { print "frame,sim_wait_ns,sim_task_ns,swap_end_ns,swap_start_ns";
for (i=1;i<=266;i++) printf "%d,0,0,%.0f,%.0f\n",2103+i,17390000*i+100000,17390000*i }' >"$VF2_FRAME_TRACE"
echo 'Core state hash: fixture'
echo 'Geometry state hash: fixture'
echo '0 underruns'
''')
            executable(runtime / "fake-bb", r'''
if [ "$1" = sha256sum ] && [ "$2" = /dev/nandb ]; then
    printf 'fixture-b  /dev/nandb\nfixture-c  /dev/nandc\n'
    exit 0
fi
if [ "$1" = sleep ]; then exit 0; fi
exec "$@"
''')
            fixture = sandbox / "supervisor-handoff"
            fixture.write_text(r'''
rt=$ACM_OVERLAY_RUNTIME
say() { echo "$*" >>"$TEST_ROOT/events"; }
start_menu() { echo menu >>"$TEST_ROOT/events"; }
''' + handoff)
            env = dict(os.environ, TEST_ROOT=str(sandbox), TEST_MODE=mode,
                       ARM_EMULATOR="qemu-arm-static", ARM_ROOT=str(root),
                       ACM_DIAG_STICK=str(sandbox / "stick"),
                       ACM_OVERLAY_RUNTIME=str(runtime),
                       ACM_OVERLAY_BUSYBOX=str(runtime / "fake-bb"))
            command = ["qemu-arm-static", "-L", str(root), str(root / "bin/busybox"), "sh", str(fixture)]
            subprocess.run(command, env=env, check=True)
            results, = diag.glob("results-*")
            assert (diag / "run-dural-once.done").exists()
            assert (results / "result").read_text().strip() == ("0" if mode == "ok" else "1")
            assert (results / "nand-1.sha256").read_bytes() == (results / "nand-2.sha256").read_bytes()
            summary = (results / "replay-2/frame-summary.txt").read_text()
            for metric in ("swap_start_ns", "swap_end_ns"):
                assert f"metric={metric} ticks=266 presents=266" in summary
            assert (results / "replay-1/exit-status").read_text().strip() == ("0" if mode == "ok" else "73")
            assert (results / "replay-1/guard/opp-receipt").exists()
            subprocess.run(command, env=env, check=True)
            events = (sandbox / "events").read_text().splitlines()
            assert events.count("replay") == 2 and events.count("menu") == 2, events
            print(f"{mode}: receipts published, marker consumed, menu reached twice, only two replays")


if __name__ == "__main__":
    main()
