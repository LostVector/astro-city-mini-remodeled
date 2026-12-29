"""Preflight and run the single reviewed kit RAM FEL session."""
import argparse
import base64
import hashlib
from datetime import datetime
import json
from pathlib import Path
import subprocess
import sys
import time

from prepare_kit_inputs import EXPECTED


DEVICE = r"USB\VID_1F3A&PID_EFE8"


DRIVER_SHA = "7d129f9efefc97e3d703ade9c34885a7aa878c3c5833da7094f77042cfea62d5"
DRIVER_PROMPT = "DRIVER CONSENT REQUIRED"
DRIVER_BEGIN = "DRIVER INSTALL START"
DRIVER_END = "DRIVER INSTALL END"
SUPPORTED_SERVICES = {"winusb", "libusbk"}


def find_fel_driver():
    # InstanceId includes a backslash immediately after the VID/PID.
    script = r"""
$ErrorActionPreference = 'Stop'
$rows = @(Get-PnpDevice -PresentOnly | Where-Object {
    $_.InstanceId.StartsWith('USB\VID_1F3A&PID_EFE8\', [StringComparison]::OrdinalIgnoreCase)
} | ForEach-Object {
    $service = Get-PnpDeviceProperty -InstanceId $_.InstanceId -KeyName DEVPKEY_Device_Service -ErrorAction SilentlyContinue
    @{id = $_.InstanceId; service = [string]$service.Data; status = $_.Status}
})
ConvertTo-Json -InputObject $rows -Compress
"""
    response = subprocess.check_output(
        ["powershell.exe", "-NoProfile", "-NonInteractive", "-Command", script],
        text=True, errors="replace", timeout=20)
    devices = json.loads(response)
    if len(devices) != 1:
        raise ValueError("Connect exactly one Astro City Mini in FEL mode.")
    return devices[0]


def driver_ready(device):
    return device["status"] == "OK" and device["service"].lower() in SUPPORTED_SERVICES


def ensure_driver(receipt, log, consent):
    device = find_fel_driver()
    if driver_ready(device):
        return
    if sys.platform == "win32" and sys.getwindowsversion().platform_version[0] < 10:
        raise ValueError("The bundled WinUSB installer requires Windows 10 or later.")
    executable = Path(__file__).resolve().parent / "driver" / "wdi-simple.exe"
    if not consent or not executable.is_file():
        raise ValueError("The USB driver is missing. Use Setup with the driver helper bundled.")
    if hashlib.sha256(executable.read_bytes()).hexdigest() != DRIVER_SHA:
        raise ValueError("USB driver helper failed verification.")
    log(DRIVER_PROMPT)
    if sys.stdin.readline().strip() != "install":
        raise ValueError("The one-time USB driver install was declined.")
    current = find_fel_driver()
    if current["id"] != device["id"]:
        raise ValueError("The connected FEL device changed before driver installation.")
    if driver_ready(current):
        return
    log(DRIVER_BEGIN)
    try:
        destination = receipt.parent / "fel-winusb"
        arguments = subprocess.list2cmdline([
            "--vid", "0x1F3A", "--pid", "0xEFE8", "--type", "0",
            "--name", "Astro City Mini FEL", "--inf", "acm-fel-winusb.inf",
            "--dest", str(destination), "--timeout", "30000",
        ])
        quote = lambda value: "'" + value.replace("'", "''") + "'"
        elevation = ("$ErrorActionPreference='Stop'; "
                     f"$child=Start-Process -FilePath {quote(str(executable))} "
                     f"-ArgumentList {quote(arguments)} -Verb RunAs -WindowStyle Hidden -Wait -PassThru; "
                     "exit $child.ExitCode")
        encoded = base64.b64encode(elevation.encode("utf-16-le")).decode("ascii")
        subprocess.run(["powershell.exe", "-NoProfile", "-NonInteractive", "-EncodedCommand", encoded],
                       check=True)
        installed = find_fel_driver()
        if installed["id"] != device["id"] or not driver_ready(installed):
            raise ValueError("Windows did not bind a compatible driver to the same FEL device.")
        log(f"USB driver verified: {installed['service']}")
    finally:
        log(DRIVER_END)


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
    parser.add_argument("--driver-consent", action="store_true", help="request consent over stdin if needed")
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
            ensure_driver(args.receipt, log, args.driver_consent)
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
