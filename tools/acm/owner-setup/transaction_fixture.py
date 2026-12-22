"""File-only transaction harness for the owner setup write protocol."""
import hashlib
import json
import os
import shutil
import stat
from pathlib import Path


PARTITIONS = tuple(f"nand{letter}" for letter in "abcdefg")
WRITE_ORDER = ("nandc", "nandb")
CHUNK_SIZE = 1024 * 1024


def checked_file(path):
    if not stat.S_ISREG(path.lstat().st_mode):
        raise ValueError(f"expected a regular disk image: {path}")
    return path


def describe(path):
    state = hashlib.sha256()
    length = 0
    with checked_file(path).open("rb") as image:
        while data := image.read(CHUNK_SIZE):
            state.update(data)
            length += len(data)
    return {"sha256": state.hexdigest(), "size": length}


def copy_image(source, destination, mode):
    with checked_file(source).open("rb") as inp, destination.open(mode) as out:
        shutil.copyfileobj(inp, out, CHUNK_SIZE)
        out.flush()
        os.fsync(out.fileno())


def verify_twice(path, expected):
    first = describe(path)
    second = describe(path)
    if first != expected or second != expected:
        raise OSError(f"double readback mismatch for {path.name}")


def install(images, candidate, receipt, allowlist, stage=lambda _stage: None):
    """Install into seven existing *file images*. Return the recorded outcome."""
    live = {name: checked_file(images / f"{name}.img") for name in PARTITIONS}
    before = {name: describe(path) for name, path in live.items()}
    pending = {name: checked_file(candidate / f"{name}.img") for name in WRITE_ORDER}
    after = {name: describe(path) for name, path in pending.items()}
    pair = tuple(before[name]["sha256"] for name in WRITE_ORDER)
    if pair not in allowlist:
        raise ValueError("unknown or mixed current boot pair")
    if any(after[name]["size"] != before[name]["size"] for name in WRITE_ORDER):
        raise ValueError("candidate length differs from partition length")
    if all(after[name] == before[name] for name in WRITE_ORDER):
        return "already-installed"
    receipt.mkdir()
    backup = receipt / "backup"
    backup.mkdir()
    journal_path = receipt / "journal.jsonl"

    def record(event, **extra):
        with journal_path.open("a", encoding="utf-8") as journal:
            journal.write(json.dumps({"event": event, **extra}) + "\n")
            journal.flush()
            os.fsync(journal.fileno())

    stage("backup")
    for name, path in live.items():
        copy_image(path, backup / path.name, "xb")
        verify_twice(backup / path.name, before[name])
    record("backup-verified", partitions=before, targets=after)
    for name, path in live.items():
        verify_twice(path, before[name])
    changed = []
    try:
        for name in WRITE_ORDER:
            stage(f"before-{name}")
            verify_twice(pending[name], after[name])
            record("write-intent", partition=name)
            changed.append(name)
            copy_image(pending[name], live[name], "r+b")
            stage(f"after-{name}")
            verify_twice(live[name], after[name])
        record("committed")
        return "committed"
    except (OSError, ValueError) as error:
        if not changed:
            record("no-write", reason=str(error))
            return "no-write"
        rollback_error = None
        for name in reversed(changed):
            try:
                verify_twice(backup / live[name].name, before[name])
                copy_image(backup / live[name].name, live[name], "r+b")
                stage(f"rollback-{name}")
                verify_twice(live[name], before[name])
            except (OSError, ValueError) as failure:
                rollback_error = failure
        if rollback_error:
            record("rollback-failed", reason=str(rollback_error))
            return "rollback-failed"
        record("rollback-verified", reason=str(error))
        return "rollback-verified"
