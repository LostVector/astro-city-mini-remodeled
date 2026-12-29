"""Discover and validate owner inputs beside Setup."""
import json
import shutil
import tempfile
import zipfile
from pathlib import Path, PurePosixPath

from setup_image import KIT, ROOT, normalize_roms, persistent_kernel, validate_kit

BACKUP_PREFIX = "Astro City Mini backup "
BACKUP_SPACE = 600 * 1024**2
KIT_RELEASE_URL = "https://github.com/acm-cfw/acm-cfw.github.io/releases/tag/acm-alpha-v0.1"
KIT_HELP = (
    "Get acm-install_20221203.zip from the ACM-CFW project (Astro City Mini alpha 0.1). "
    "Only this ZIP is needed. Skip the Batocera image."
)
FEL_FILES = {
    "sunxi-fel.exe": "626a16c6fa8ff9638a52222452d7bed7f5922537f530494be4ba0845bca23203",
    "libusb-1.0.dll": "20e5ce87947c79c83624dea087fe195cc8219bbd06e7ec2cd7eb025d9d16a73f",
    "libwinpthread-1.dll": "213b6addab856feb85df1a22a75cdb9c010b2e3656322e1319d0def3e406531c",
}
REQUIRED_KIT = {*KIT, *FEL_FILES, "install_uRamdisk"}
VALIDATION_ERRORS = (OSError, ValueError, RuntimeError, zipfile.BadZipFile, SystemExit)


def checked_kit(folder):
    validate_kit(folder)
    persistent_kernel(folder)
    # The runner also pins the executable; check it before the erase.
    from owner_workflow import digest
    for name, expected in FEL_FILES.items():
        if digest(folder / "data" / name) != expected:
            raise ValueError(f"the kit's {name} does not match")
    return folder


def zip_kit(archive, out):
    with zipfile.ZipFile(archive) as source:
        groups = {}
        for item in source.infolist():
            path = PurePosixPath(item.filename)
            if len(path.parts) < 2 or path.parts[-2] != "data" or path.name not in REQUIRED_KIT:
                continue
            if path.is_absolute() or ".." in path.parts or item.file_size > 8 * 1024**2:
                raise ValueError("invalid kit ZIP member")
            group = groups.setdefault(path.parent, {})
            if path.name in group:
                raise ValueError("duplicate kit ZIP member")
            group[path.name] = item
        valid = [group for group in groups.values() if REQUIRED_KIT <= group.keys()]
        if len(valid) != 1:
            return None
        data = out / "data"
        data.mkdir(parents=True)
        for name, item in valid[0].items():
            with source.open(item) as inp, (data / name).open("xb") as dest:
                shutil.copyfileobj(inp, dest)
    return checked_kit(out)


def scan(folder, scratch):
    rows = {}
    entries = sorted(folder.iterdir(), key=lambda p: p.name.casefold())
    archives = [p for p in entries if p.is_file() and p.suffix.lower() == ".zip"]
    kit = None
    for p in entries:
        if p.is_dir() and not p.name.startswith(BACKUP_PREFIX) and (p / "data").is_dir():
            try:
                kit = checked_kit(p)
            except VALIDATION_ERRORS:
                continue
            rows["ACM-CFW kit"] = (True, p.name)
            break
    if kit is None:
        for index, path in enumerate(archives):
            try:
                kit = zip_kit(path, scratch / f"kit-{index}")
            except VALIDATION_ERRORS:
                continue
            if kit:
                rows["ACM-CFW kit"] = (True, path.name)
                break
    if kit is None:
        rows["ACM-CFW kit"] = (False, KIT_HELP)

    manifest = json.loads((ROOT / "rom-manifest.json").read_text(encoding="utf-8"))
    roms = {}
    for key, requirement in manifest["requirements"].items():
        label = f"{requirement['label']} · {manifest['target_romset']}"
        output = scratch / f"{key}.zip"
        try:
            normalize_roms(archives, manifest["sets"][key], output,
                                          parent=key, requirement=requirement)
        except VALIDATION_ERRORS as error:
            rows[label] = (False, str(error))
        else:
            roms[key] = output
            rows[label] = (True, f"{len(manifest['sets'][key])} files verified. 0.287+ if files match.")

    release = folder / "usb-release"
    build = folder / "owner-build"
    frontends = ("vf2/runtime/vf2-acm", "vf2/runtime/daytona-acm")
    if build.is_dir():
        release_ok = (not (release / "boot/batocera").exists() and
                      all(not (release / name).exists() for name in frontends) and
                      all((build / name).is_file() for name in (
                          "manifest.json", "boot/batocera.template", "vf2/owner-tgp-bootstrap.exe",
                          "daytona/owner-tgp-bootstrap.exe",
                          "toolchain/bin/arm-linux-gnueabihf-g++.exe",
                          "toolchain/bin/arm-linux-gnueabihf-strip.exe",
                      )))
    else:
        release_ok = all((release / name).is_file() for name in ("boot/batocera", *frontends))
    rows["Setup files"] = (release_ok, "Included" if release_ok else
                               "Restore the bundled Setup folders beside the executable.")
    try:
        with tempfile.NamedTemporaryFile(dir=folder):
            free = shutil.disk_usage(folder).free
        if free < BACKUP_SPACE:
            raise ValueError()
        rows["Backup space"] = (True, f"{free / 1024**3:.1f} GB free. The backup will be saved here.")
    except OSError:
        rows["Backup space"] = (False, "Move Setup and its files to a folder you can write to.")
    except ValueError:
        rows["Backup space"] = (False, "Free at least 600 MB here, then check again.")
    return rows, (kit, roms.get("vf2"), roms.get("daytona"), release)
