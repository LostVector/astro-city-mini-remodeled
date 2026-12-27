"""Exercise the packaged ARM maintenance job against disposable NAND images."""
import argparse
import hashlib
import lzma
import os
from pathlib import Path
import subprocess
import tempfile

from setup_image import acmimg


def digest(data):
    return hashlib.sha256(data).hexdigest()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("ramdisk", type=Path)
    args = parser.parse_args()
    image = acmimg.parse_uimage(args.ramdisk.read_bytes(), "maintenance")
    with tempfile.TemporaryDirectory() as directory:
        root = Path(directory)
        for item in acmimg.parse_cpio(lzma.decompress(image["payload"])):
            path = root / item["name"]
            if item["mode"] & 0o170000 == 0o040000:
                path.mkdir()
            elif item["mode"] & 0o170000 == 0o100000:
                path.write_bytes(item["data"])
                path.chmod(0o755)
        for script in ("init", "maintenance-job.sh", "device-adapter.sh", "installer-init.sh"):
            subprocess.run(["qemu-arm-static", root / "bin/busybox", "sh", "-n", root / script], check=True)
        live, maint, install = (root / x for x in ("dev", "vf2/maint", "owner-setup/kit-production"))
        (maint / "factory").mkdir(parents=True)
        (install / "target").mkdir(parents=True)
        values = {key: (key.ljust(16) * 512).encode()
                  for key in ("r1b_b", "r1b_c", "factory_b", "factory_c", "production_b", "production_c")}
        for key in ("r1b_c", "factory_c", "production_c"):
            values[key] += b"\0" * 4194304
        pins = root / "fixture-pins"
        pairs = (f'{digest(values["factory_c"])} {digest(values["factory_b"])}\n'
                 f'{digest(values["production_c"])} {digest(values["production_b"])}\n')
        pins.write_text("".join(f"{k}={digest(v)}\n" for k, v in values.items()) +
                        f"production_pairs={digest(pairs.encode())}\n")
        parts = [f"nand{x}" for x in "abcdefg"]
        initial = {part: b"unchanged" * 512 for part in parts}
        initial.update(nandb=values["r1b_b"], nandc=values["r1b_c"])
        for part, data in initial.items():
            (live / part).write_bytes(data)
        # Preserve cabinet node names in replay. The fixture backend alone
        # substitutes regular-file checks and omits kernel block flush ioctls.
        adapter = root / "device-adapter.sh"
        adapter.write_text(adapter.read_text().replace('%s/%s.img', '%s/%s'))
        for suffix in ("b", "c"):
            (maint / f"factory/nand{suffix}.img").write_bytes(values[f"factory_{suffix}"])
            (install / f"target/nand{suffix}.img").write_bytes(values[f"production_{suffix}"])
        (install / "allowed-pairs").write_text(pairs)
        env = dict(os.environ, ACM_MAINT_STATE=str(root / "state"), ACM_MAINT_PINS=str(pins),
                   ACM_DEVICE_ADAPTER=str(adapter), ACM_INSTALL_SCRIPT=str(root / "installer-init.sh"),
                   ACM_FIXTURE_BUSYBOX=str(root / "bin/busybox"), ACM_FIXTURE_QEMU="qemu-arm-static",
                   ACM_MAINT_PROGRESS_SCRIPT=str(root / "maintenance-progress.sh"),
                   ACM_MAINT_PROGRESS_DIR=str(root / "progress"))
        progress = root / "maintenance-progress.sh"
        history = root / "history"
        progress.write_text(progress.read_text().replace(
            'bb mv -f "$ACM_MAINT_STATE.new" "$ACM_MAINT_STATE"',
            f'bb mv -f "$ACM_MAINT_STATE.new" "$ACM_MAINT_STATE" && '
            f'bb cat "$ACM_MAINT_STATE" >>"{history}"'))

        def run(action, expected, b, c):
            (maint / "job").write_text(action + "\n")
            history.write_text("")
            command = ["qemu-arm-static", root / "bin/busybox", "sh", root / "maintenance-job.sh",
                       live, maint, install]
            result = subprocess.run(command, env=env)
            log = maint / f"{action}.log"
            assert result.returncode == expected, (action, result.returncode, log.read_text() if log.exists() else "")
            assert (live / "nandb").read_bytes() == values[b]
            assert (live / "nandc").read_bytes() == values[c]
            assert all((live / p).read_bytes() == initial[p] for p in parts if p not in ("nandb", "nandc"))
            fills = [int(line.split()[1]) for line in history.read_text().splitlines()]
            assert fills == sorted(fills), (action, fills)
            if expected == 0 and action != "owner-install":
                assert len(set(fills)) > 1 and fills[-1] == 119, (action, fills)
            print(action, expected)
            log.unlink(missing_ok=True)

        run("invalid", 10, "r1b_b", "r1b_c")
        run("restore-C", 14, "r1b_b", "r1b_c")
        run("dump", 0, "r1b_b", "r1b_c")
        run("dump", 14, "r1b_b", "r1b_c")
        (maint / "pc-verified").write_text(digest((maint / "dump/SHA256SUMS").read_bytes()) + "\n")
        run("restore-B", 12, "r1b_b", "r1b_c")
        archive = maint / "dump/nanda.img"
        backup = archive.read_bytes()
        archive.write_bytes(b"corrupt")
        run("restore-C", 14, "r1b_b", "r1b_c")
        archive.write_bytes(backup)
        # Fail the second write chunk after the first has changed live NAND C.
        inject = root / "fault-qemu"
        inject.write_text('''#!/bin/sh
case "$*" in
    *" dd if="*"/factory/nandc.img of="*" skip=1 "*)
        printf 'second chunk failed\n' >"$ACM_FAULT_RECEIPT"
        exit 1 ;;
esac
exec qemu-arm-static "$@"
''')
        inject.chmod(0o755)
        env.update(ACM_FIXTURE_QEMU=str(inject), ACM_FAULT_RECEIPT=str(root / "fault-receipt"))
        run("restore-C", 20, "r1b_b", "r1b_c")
        assert (root / "fault-receipt").read_text() == "second chunk failed\n"
        env["ACM_FIXTURE_QEMU"] = "qemu-arm-static"
        run("restore-C", 0, "r1b_b", "factory_c")
        run("restore-B", 0, "factory_b", "factory_c")
        run("install-resume", 12, "factory_b", "factory_c")
        target = install / "target/nandc.img"
        target.write_bytes(b"unexpected production image")
        run("install-checkpoint", 13, "factory_b", "factory_c")
        target.write_bytes(values["production_c"])
        run("install-checkpoint", 0, "factory_b", "production_c")
        run("install-checkpoint", 12, "factory_b", "production_c")
        run("install-resume", 0, "production_b", "production_c")
        run("owner-install", 0, "production_b", "production_c")
        for name in ("journal", "backup", "target-pair"):
            (install / name).rename(root / f"first-{name}")
        (live / "nandc").write_bytes(values["r1b_c"])
        run("owner-install", 12, "production_b", "r1b_c")
        for suffix in ("b", "c"):
            (live / f"nand{suffix}").write_bytes(values[f"factory_{suffix}"])
        run("owner-install", 0, "production_b", "production_c")
        (maint / "pc-verified").write_text(digest((install / "backup/SHA256SUMS").read_bytes()) + "\n")
        run("owner-restore-B", 12, "production_b", "production_c")
        run("owner-restore-C", 0, "production_b", "factory_c")
        run("owner-restore-B", 0, "factory_b", "factory_c")


if __name__ == "__main__":
    main()
