"""Validated staging, removable-volume formatting, and backup import for Setup."""
import base64
import hashlib
import json
from pathlib import Path
import shutil
import subprocess
from tempfile import mkdtemp
import zipfile

from owner_boot import BOOT_SHA
from setup_image import ROOT, normalize_roms, persistent_kernel, validate_kit
from owner_payload import OWNER_C, OWNER_PAIRS, PREFIX_SHA


TARGETS = {
    "allowed-pairs": hashlib.sha256(OWNER_PAIRS).hexdigest(),
    "nandb.prefix": PREFIX_SHA,
    "target/nandc.img": OWNER_C,
}
JOB = Path("vf2/maint/job")
INSTALL = Path("owner-setup/kit-production")
BACKUP_JOB = INSTALL / "factory-backup-session"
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
    matches = [item for item in eligible_sticks() if item["DiskIdentity"] == stick["DiskIdentity"]]
    if len(matches) != 1:
        raise ValueError("The formatted stick could not be identified.")
    formatted, = matches
    if formatted["FileSystem"] != "FAT32":
        raise ValueError("Windows did not report a verified FAT32 volume.")
    return formatted


def check_inputs(kit, vf2, daytona, release, target, stage, *, local_boot=False):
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
        if name == "boot" and local_boot and not tree.exists():
            continue
        if not tree.is_dir() or tree.is_symlink() or any(p.is_symlink() for p in tree.rglob("*")):
            raise ValueError(f"The release folder is missing a valid {name} directory.")
        ignore = ("savedata", "maint", "diag", "batocera") if local_boot and name == "boot" else (
            "savedata", "maint", "diag")
        shutil.copytree(tree, stage / name, dirs_exist_ok=True, ignore=shutil.ignore_patterns(*ignore))
    boot = stage / "boot/batocera"
    if not boot.is_file() or (local_boot and digest(boot) != BOOT_SHA):
        raise ValueError("boot/batocera is missing or failed verification.")
    for name, expected in TARGETS.items():
        file = target / name
        if not file.is_file() or digest(file) != expected:
            raise ValueError(f"The local production target is missing or changed: {name}.")
        destination = stage / INSTALL / name
        destination.parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(file, destination)


def stage_backup_session(volume):
    if (volume / BACKUP_JOB).exists() or (volume / JOB.parent / "owner-backup.log").exists():
        raise ValueError("This stick has an earlier backup session. Keep it for recovery.")
    (volume / INSTALL).mkdir(parents=True, exist_ok=True)
    set_job(volume, "owner-backup")


def stage_verified_backup(archive, stage):
    from owner_splash import verify_backup

    verify_backup(archive)
    target = stage / INSTALL / "backup"
    target.mkdir(parents=True)
    names = ("SHA256SUMS", "pc-verified", *(f"nand{part}.img" for part in "abcdefg"))
    for name in names:
        shutil.copyfile(archive / name, target / name)
    verify_backup(target)


def receipt_ends(path, expected):
    return path.is_file() and path.read_text().splitlines()[-1:] == [expected]


def restored_receipt(volume):
    maint = volume / JOB.parent
    install = maint / "owner-install.log"
    installed_at = install.stat().st_mtime_ns if receipt_ends(install, "exit=0") else -1
    if receipt_ends(maint / "factory-restored", "factory-restored"):
        return True
    if (maint / "reinstall-pending").is_file() and not committed_install(volume):
        return True
    # The job marker also orders legacy receipts when the Mini's clock differs.
    job = volume / JOB
    journal = maint / "owner-restore.journal"
    if receipt_ends(journal, "factory-restored") and (
        receipt_ends(job, "owner-restore") or journal.stat().st_mtime_ns > installed_at
    ):
        return True
    legacy = [maint / name for name in ("owner-restore-C.log", "owner-restore-B.log")]
    return all(receipt_ends(path, "exit=0") for path in legacy) and (
        receipt_ends(job, "owner-restore-B") or all(path.stat().st_mtime_ns > installed_at for path in legacy)
    )



def committed_install(volume):
    journal = volume / INSTALL / "journal"
    return (
        (receipt_ends(journal, "committed") or receipt_ends(journal, "already-installed"))
        and receipt_ends(volume / JOB.parent / "owner-install.log", "exit=0")
    )


def installed_receipt(volume):
    return committed_install(volume) and not restored_receipt(volume)


def mark_factory_restored(volume):
    marker = volume / JOB.parent / "factory-restored"
    pending = marker.with_name(marker.name + ".setup-new")
    with pending.open("xb") as output:
        output.write(b"factory-restored\n")
    pending.replace(marker)


def prepare_reinstall(volume):
    if not restored_receipt(volume):
        raise ValueError("The selected stick no longer has a verified factory restore.")
    install = volume / INSTALL
    journal = install / "journal"
    if journal.exists() and not (
        receipt_ends(journal, "committed") or receipt_ends(journal, "already-installed")
    ):
        raise ValueError("An earlier install is incomplete. Open the stick receipts before retrying.")
    if not journal.exists() and (install / "backup").exists():
        raise ValueError("An earlier install left a backup in progress. Open the stick receipts before retrying.")
    maint = volume / JOB.parent
    (maint / "reinstall-pending").touch()
    receipts = (
        "owner-install.log", "owner-restore.log", "owner-restore.journal",
        "owner-restore-C.log", "owner-restore-B.log", "pc-verified",
        "owner-splash", "owner-update-C.log", "owner-update-C.journal",
        "owner-rollback-C.log", "owner-rollback-C.journal",
        "owner-centered", "owner-center-C.log", "owner-center-C.journal",
        "firmware-fingerprint.txt", "firmware-fingerprint.txt.setup-new",
    )
    if journal.exists() or any((maint / name).exists() for name in receipts):
        # Preserve the old backup and receipts in a separate on-stick folder.
        archive = Path(mkdtemp(prefix="before-reinstall-", dir=install.parent))
        if install.exists():
            install.rename(archive / install.name)
        for name in receipts:
            source = maint / name
            if source.exists():
                source.rename(archive / name)
    (maint / "factory-restored").unlink(missing_ok=True)


def clear_completed_reinstall(volume):
    pending = volume / JOB.parent / "reinstall-pending"
    if pending.is_file() and installed_receipt(volume):
        pending.unlink(missing_ok=True)


def copy_stage(stage, volume, update=False, *, reinstall=False):
    for source in sorted(stage.rglob("*")):
        if not source.is_file():
            continue
        relative = source.relative_to(stage)
        if update and relative.parts[0] == "owner-setup":
            continue
        target = volume / relative
        preserve_art = (update or reinstall) and relative.parts[:3] == ("vf2", "stock", "images")
        if preserve_art and target.exists():
            continue
        target.parent.mkdir(parents=True, exist_ok=True)
        temporary = target.with_name(target.name + ".setup-new")
        with temporary.open("xb") as output, source.open("rb") as stream:
            shutil.copyfileobj(stream, output)
        if digest(temporary) != digest(source):
            raise ValueError(f"USB readback failed for {relative}.")
        if preserve_art:
            # On Windows rename fails if a file appeared after the existence check.
            try:
                temporary.rename(target)
            except FileExistsError:
                temporary.unlink()
                continue
        else:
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
