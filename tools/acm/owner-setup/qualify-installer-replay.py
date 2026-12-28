import argparse
import os
import subprocess
import shutil
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import acmimg

parser = argparse.ArgumentParser()
parser.add_argument("ramdisk", type=Path)
parser.add_argument("output", type=Path)
args = parser.parse_args()
root = args.output.resolve()
root.mkdir()
emulator = shutil.which("qemu-arm-static")
if not emulator:
    parser.error("qemu-arm-static is required")
image = acmimg.parse_uimage(args.ramdisk.read_bytes(), "replay")
for entry in acmimg.parse_cpio(acmimg.gunzip_first(image["payload"])):
    path = root / "extracted" / entry["name"]
    if entry["mode"] & 0o170000 == 0o040000:
        path.mkdir(parents=True, exist_ok=True)
    else:
        path.write_bytes(entry["data"])
        path.chmod(entry["mode"] & 0o777)

bs = root / "extracted/bin/busybox"
init = root / "extracted/init"
env = dict(os.environ, ACM_FIXTURE_BUSYBOX=str(bs), ACM_FIXTURE_QEMU=emulator, ACM_DEVICE_ADAPTER=str(root / "extracted/device-adapter.sh"))


def fixture(name):
    live, job = (root / "cases" / name / part for part in ("live", "job"))
    live.mkdir(parents=True)
    (job / "target").mkdir(parents=True)
    for ch in "abcdefg":
        (live / ("nand" + ch + ".img")).write_bytes(b"factory" * 1024)
    for ch in "bc":
        (job / "target" / ("nand" + ch + ".img")).write_bytes(b"enhance" * 1024)
    h = acmimg.sha256(b"factory" * 1024)
    (job / "allowed-pairs").write_text(f"{h} {h}\n")
    return live, job


def replay(name, args, want, live, job, current_env=env):
    result = subprocess.run([emulator, bs, "sh", init, live, job, args],
                            env=current_env, capture_output=True, text=True)
    assert result.returncode == want, (name, result.returncode, result.stdout, result.stderr)
    print(name, result.returncode, flush=True)


live, job = fixture("checkpoint")
replay("stop after C", "checkpoint", 80, live, job)
assert (live / "nandc.img").read_bytes() == b"enhance" * 1024
assert (live / "nandb.img").read_bytes() == b"factory" * 1024
replay("resume B", "resume", 0, live, job)
assert (live / "nandb.img").read_bytes() == b"enhance" * 1024
for ch in "adefg":
    assert (live / ("nand" + ch + ".img")).read_bytes() == b"factory" * 1024
live, job = fixture("unknown")
(live / "nandb.img").write_bytes(b"unknown" * 1024)
replay("unknown pair", "start", 12, live, job)
assert not (job / "journal").exists()
live, job = fixture("short")
(job / "target/nandb.img").write_bytes(b"short")
replay("short target", "start", 13, live, job)
live, job = fixture("ordinary")
replay("normal install", "start", 0, live, job)
h = acmimg.sha256(b"enhance" * 1024)
with (job / "allowed-pairs").open("a") as allowlist:
    allowlist.write(f"{h} {h}\n")
(job / "journal").rename(job / "completed-journal")
replay("known pair already installed", "start", 0, live, job)
assert (job / "journal").read_text().strip() == "already-installed"
live, job = fixture("corrupt-resume")
replay("checkpoint before wrong B", "checkpoint", 80, live, job)
(live / "nandb.img").write_bytes(b"unknown" * 1024)
replay("mixed resume rejected", "resume", 12, live, job)

wrapper = root / "fault-runner"
wrapper.write_text("""#!/bin/sh
if [ "$2" = dd ]; then
    case "$3:$FAULT" in
        */target/nandb.img:b|*/target/nandc.img:c|*/target/nandb.img:rollback|*/backup/nandb.img:rollback)
            exit 1 ;;
    esac
fi
exec qemu-arm-static "$@"
""")
wrapper.chmod(0o755)
for name, want in (("c", 20), ("b", 20), ("rollback", 21)):
    live, job = fixture("fault-" + name)
    replay("failed write " + name, "start", want, live, job,
           dict(env, ACM_FIXTURE_QEMU=str(wrapper), FAULT=name))
    assert (live / "nandc.img").read_bytes() == b"factory" * 1024

live, job = fixture("symlink")
partition = live / "nandc.img"
partition.rename(live / "real-nandc.img")
partition.symlink_to("real-nandc.img")
replay("partition symlink rejected", "start", 10, live, job)
assert not (job / "journal").exists()

live, job = fixture("cabinet-backend")
replay("cabinet mode rejects fixtures", "start", 10, live, job,
       dict(env, ACM_INSTALL_BACKEND="cabinet", ACM_INSTALL_APPROVED="1"))
replay("cabinet mode rejects fixture launcher", "start", 10, Path("/dev"), job,
       dict(env, ACM_INSTALL_BACKEND="cabinet", ACM_INSTALL_APPROVED="1"))
assert not (job / "journal").exists()
