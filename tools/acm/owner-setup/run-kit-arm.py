"""Preflight and run the single reviewed kit RAM FEL session."""
import argparse
from datetime import datetime
import json
from pathlib import Path
import subprocess
import time

from prepare_kit_inputs import EXPECTED


DEVICE = r"USB\VID_1F3A&PID_EFE8"


def wait_for_device(present, child, launch, log):
    while not present():
        if child.poll() is not None:
            child = launch()
            log(f"LISTENING PID {child.pid}; restarted handshake helper")
        time.sleep(0.2)
    return child


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("manifest", type=Path)
    parser.add_argument("receipt", type=Path)
    parser.add_argument("--run", action="store_true", help="start FEL after explicit approval")
    parser.add_argument("--mock", action="store_true", help="replay verified commands without USB")
    args = parser.parse_args()
    if args.run and args.mock:
        parser.error("select either --run or --mock")
    with args.receipt.open("x", encoding="utf-8") as receipt:
        def log(message):
            line = f"{datetime.now().astimezone().isoformat(timespec='seconds')} {message}"
            print(line, flush=True)
            print(line, file=receipt, flush=True)

        def command(argv):
            row = subprocess.run(argv, capture_output=True, text=True, errors="replace", timeout=120)
            log(f"rc={row.returncode} {argv}")
            if row.stdout.strip():
                log(row.stdout.strip())
            if row.stderr.strip():
                log(row.stderr.strip())
            row.check_returncode()
            return row.stdout

        def present():
            output = subprocess.check_output(
                ["pnputil.exe", "/enum-devices", "/connected", "/deviceid", DEVICE],
                text=True, errors="replace")
            if "VID_1F3A&PID_EFE8" in output.upper():
                return True
            if "No devices were found" in output:
                return False
            raise ValueError(f"ambiguous PnP output: {output.strip()}")

        try:
            manifest = json.loads(args.manifest.read_text(encoding="utf-8"))
            paths, commands = EXPECTED(manifest)
            for path, digest in paths.items():
                log(f"SHA-256 verified {digest} {path}")
            if args.mock:
                log("LISTENING (mock)")
                log("MOCK A33 ver rc=0; no USB opened")
                for argv in commands:
                    log(f"MOCK rc=0 {argv}")
                log("PASS six mock RAM-transfer commands")
                return 0
            if present():
                raise ValueError("FEL device is already connected")
            processes = command(["tasklist.exe", "/FI", "IMAGENAME eq sunxi-fel-handshake.exe", "/FO", "CSV", "/NH"])
            if "sunxi-fel-handshake.exe" in processes.lower():
                raise ValueError("another handshake process is running")
            if not args.run:
                log("PASS preflight only; no listener started")
                return 0
            helper = next(path for path in paths if path.name == "sunxi-fel-handshake.exe")
            with args.receipt.with_suffix(".handshake.log").open("xb") as helper_log:
                def launch():
                    return subprocess.Popen([str(helper)], cwd=helper.parent,
                                            stdout=helper_log, stderr=subprocess.STDOUT,
                                            creationflags=subprocess.CREATE_NO_WINDOW)

                child = launch()
                log(f"LISTENING PID {child.pid}; plug in the PC end once with the Mini switch ON")
                try:
                    child = wait_for_device(present, child, launch, log)
                    log("BootROM FEL device detected")
                    try:
                        child.wait(timeout=10)
                    except subprocess.TimeoutExpired:
                        log("Handshake helper still running after enumeration")
                finally:
                    if child.poll() is None:
                        child.terminate()
                        child.wait(timeout=5)
                    log(f"Handshake helper rc={child.returncode}")
            version = command([commands[0][0], "ver"])
            if "AWUSBFEX soc=00001667(A33)" not in version:
                raise ValueError("unexpected FEL BootROM version")
            for argv in commands:
                log(f"TRANSFER START {argv[3:5]}")
                command(argv)
            log("PASS six RAM-transfer commands")
            return 0
        except (OSError, ValueError, TimeoutError, subprocess.SubprocessError) as error:
            log(f"FAIL {error}")
            return 1


if __name__ == "__main__":
    raise SystemExit(main())
