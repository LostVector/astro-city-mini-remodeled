"""Validated staging, removable-volume formatting, and backup import for Setup."""
import base64
import hashlib
import json
from pathlib import Path
import shutil
import subprocess
import zipfile

from setup_image import ROOT, normalize_roms, persistent_kernel, validate_kit


TARGETS = {
    "allowed-pairs": "9b79eed71d14def7608f9dcd0733f8f9d1ded4e1eddb30d9795deeb843016d9b",
    "target/nandb.img": "b5700e2924a09cf59dc1d46055523807b8aeefacc39df6ee205a9f7d9c08a6bf",
    "target/nandc.img": "ed73652c7c6e4172b053a124884aab533c125766bdc8de0736d6d7679f95ee8d",
}
JOB = Path("vf2/maint/job")
INSTALL = Path("owner-setup/kit-production")
POWERSHELL = ["powershell.exe", "-NoProfile", "-NonInteractive"]


def digest(path):
    with path.open("rb") as source:
        return hashlib.file_digest(source, "sha256").hexdigest()


def eligible_sticks():
    command = POWERSHELL + ["-ExecutionPolicy", "Bypass", "-File", str(ROOT / "windows-stick.ps1")]
    result = subprocess.run(command, capture_output=True, check=True, text=True)
    return json.loads(result.stdout)


def find_stick(identity):
    for stick in eligible_sticks():
        if stick["Identity"] == identity:
            return stick
    raise ValueError("The selected USB stick changed. Refresh and select it again.")


def format_stick(selected):
    stick = find_stick(selected["Identity"])
    script = str(ROOT / "windows-stick.ps1").replace("'", "''")
    command = (
        f"& '{script}' -Action Format -Letter {stick['Letter']} -Identity {stick['Identity']}; "
        "exit $LASTEXITCODE"
    )
    encoded = base64.b64encode(command.encode("utf-16-le")).decode("ascii")
    elevated = (
        "try { $worker = Start-Process powershell.exe -Verb RunAs -Wait -PassThru "
        f"-ArgumentList '-NoProfile -NonInteractive -ExecutionPolicy Bypass -EncodedCommand {encoded}'; "
        "exit $worker.ExitCode } catch { exit 1 }"
    )
    if subprocess.run(POWERSHELL + ["-Command", elevated]).returncode:
        raise ValueError("Windows did not format the stick. Check the stick and the administrator prompt.")
    formatted = find_stick(stick["Identity"])
    if formatted["FileSystem"] != "FAT32":
        raise ValueError("Windows did not report a verified FAT32 volume.")
    return Path(f"{formatted['Letter']}:/")


def check_inputs(kit, vf2, daytona, release, target, stage):
    try:
        validate_kit(kit)
        persistent_kernel(kit)
    except (OSError, ValueError) as error:
        raise ValueError(f"Select an intact ACM-CFW 20221203 kit folder. {error}") from error
    manifest = json.loads((ROOT / "rom-manifest.json").read_text(encoding="utf-8"))["sets"]
    for name, archive in (("vf2", vf2), ("daytona", daytona)):
        try:
            destination = stage / "roms" / f"{name}.zip"
            destination.parent.mkdir(exist_ok=True)
            normalize_roms([archive], manifest[name], destination)
        except (OSError, ValueError, zipfile.BadZipFile) as error:
            raise ValueError(f"The {name.upper()} ZIP failed validation. {error}") from error
    for name in ("boot", "vf2"):
        tree = release / name
        if not tree.is_dir() or tree.is_symlink() or any(p.is_symlink() for p in tree.rglob("*")):
            raise ValueError(f"The release folder is missing a valid {name} directory.")
        shutil.copytree(tree, stage / name, dirs_exist_ok=True, ignore=shutil.ignore_patterns("savedata", "maint", "diag"))
    if not (stage / "boot/batocera").is_file():
        raise ValueError("The release folder is missing boot/batocera.")
    for name, expected in TARGETS.items():
        file = target / name
        if not file.is_file() or digest(file) != expected:
            raise ValueError(f"The local production target is missing or changed: {name}.")
        destination = stage / INSTALL / name
        destination.parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(file, destination)


def installed_receipt(volume):
    journal = volume / INSTALL / "journal"
    receipt = volume / "vf2/maint/owner-install.log"
    return (journal.is_file() and journal.read_text().splitlines()[-1:] in (["committed"], ["already-installed"]) and
            receipt.is_file() and receipt.read_text().splitlines()[-1:] == ["exit=0"])


def copy_stage(stage, volume, update=False):
    for source in sorted(stage.rglob("*")):
        if not source.is_file():
            continue
        relative = source.relative_to(stage)
        if update and relative.parts[0] == "owner-setup":
            continue
        target = volume / relative
        target.parent.mkdir(parents=True, exist_ok=True)
        temporary = target.with_name(target.name + ".setup-new")
        with temporary.open("xb") as output, source.open("rb") as stream:
            shutil.copyfileobj(stream, output)
        if digest(temporary) != digest(source):
            raise ValueError(f"USB readback failed for {relative}.")
        temporary.replace(target)
        if digest(target) != digest(source):
            raise ValueError(f"USB verification failed for {relative}.")
    for game in ("VF2", "DAYTONA"):
        (volume / "vf2/savedata" / game).mkdir(parents=True, exist_ok=True)
    if not update:
        set_job(volume, "owner-install")


def set_job(volume, name):
    path = volume / JOB
    path.parent.mkdir(parents=True, exist_ok=True)
    pending = path.with_name("job.setup-new")
    with pending.open("xb") as stream:
        stream.write(name.encode("ascii"))
    pending.replace(path)
    if path.read_bytes() != name.encode("ascii"):
        raise ValueError("USB job verification failed.")
