"""Frozen wizard walkthrough using a mock stick and the reviewed FEL mock."""
import base64
import os
from pathlib import Path
from unittest.mock import Mock, patch
import subprocess
import sys
import tkinter as tk


def capture(hwnd, path):
    destination = str(path.resolve()).replace("'", "''")
    snippet = f"""
Add-Type -AssemblyName System.Drawing
Add-Type @'
using System;
using System.Runtime.InteropServices;
public static class Capture {{
  [DllImport("user32.dll")] public static extern IntPtr SetThreadDpiAwarenessContext(IntPtr context);
  [DllImport("user32.dll")] public static extern bool GetWindowRect(IntPtr w, out Rect r);
  [DllImport("dwmapi.dll")] public static extern int DwmGetWindowAttribute(IntPtr w, int attribute, out Rect r, int size);
  public struct Rect {{ public int left, top, right, bottom; }}
}}
'@
$null=[Capture]::SetThreadDpiAwarenessContext([IntPtr](-4))
$w=[IntPtr]{hwnd}
$r=New-Object Capture+Rect
if (![Capture]::GetWindowRect($w,[ref]$r)) {{ exit 1 }}
$visible=New-Object Capture+Rect
if ([Capture]::DwmGetWindowAttribute($w,9,[ref]$visible,16) -eq 0) {{ $r=$visible }}
$bmp=[System.Drawing.Bitmap]::new($r.right-$r.left,$r.bottom-$r.top)
$g=[System.Drawing.Graphics]::FromImage($bmp)
$g.CopyFromScreen($r.left,$r.top,0,0,$bmp.Size)
$g.Dispose()
$bmp.Save('{destination}',[System.Drawing.Imaging.ImageFormat]::Png)
$bmp.Dispose()
"""
    encoded = base64.b64encode(snippet.encode("utf-16-le")).decode("ascii")
    subprocess.run(["powershell.exe", "-NoProfile", "-EncodedCommand", encoded],
                   check=True, creationflags=subprocess.CREATE_NO_WINDOW, timeout=15)


def run(setup, backend, manifest, output, create_window):
    import time

    wizard_module = sys.modules[setup.__module__]
    output.mkdir()
    root = create_window()
    scale = float(os.environ.get("ACM_WIZARD_DEMO_SCALE", "1"))
    root.tk.call("tk", "scaling", (96 / 72) * scale)
    root.attributes("-topmost", True)
    mock_stick = {"Identity": "mock", "Letter": "R", "Size": 16*1024**3,
                  "Model": "Mock USB stick", "PartitionSize": 16*1024**3}

    class Demo(setup):
        def refresh_sticks(self, serial):
            self.draw_sticks([mock_stick])

        def watch_receipt(self, serial):
            assert serial == self.serial

        def progress(self, variable=None):
            self.demo_progress = variable if variable is not None else tk.IntVar(value=36)
            super().progress(self.demo_progress)

    demo = Demo(root, output.parent)
    from wizard import window_size
    width, height = window_size(root, (1366, 768))
    root.geometry(f"{width}x{height}+25+25")

    def shot(name):
        root.update()
        assert demo.nav.winfo_ismapped() and demo.nav.winfo_rooty() + demo.nav.winfo_height() <= (
            root.winfo_rooty() + root.winfo_height()), name
        time.sleep(.12)
        hwnd = int(root.wm_frame(), 16)
        capture(hwnd, output / f"{name}.png")

    original_directory = demo.directory
    demo.directory = output / "mock-owner-setup"
    (demo.directory / "owner-build").mkdir(parents=True)
    demo.preflight_result(({key: (True, detail) for key, detail in (
        ("ACM-CFW kit", "Owner kit ZIP"), ("Virtua Fighter 2 (vf2.zip, Version 2.1) · MAME 0.289", "36 files verified. 0.287+ if files match."),
        ("Daytona USA (daytona.zip, Revision A) · MAME 0.289", "35 files verified. 0.287+ if files match."), ("Setup files", "Included"),
        ("Backup space", "The backup will be saved beside Setup."),
    )}, None))
    shot("01-preflight")
    assert not demo.scrollbar.winfo_ismapped(), "Passing preflight scrolls"
    demo.inputs = (manifest, Path("vf2.zip"), Path("daytona.zip"))
    pending = []
    build_result = {"vf2": Path("verified-vf2"), "daytona": Path("verified-daytona")}
    volume = output / "mock-stick"
    receipts = volume / "vf2/maint"
    receipts.mkdir(parents=True)

    with patch.object(demo, "work", side_effect=lambda *args: pending.append(args)):
        demo.next.invoke()
        shot("01a-looking-for-backup")
        check, ready, _ = pending.pop()
        assert check(None) is None
        ready(None)
        assert demo.action == "owner-backup"
        assert demo.steps["text"].startswith("STEP 2 OF 7")
        shot("02-select-backup-stick")
        with patch.object(wizard_module, "stick_root", return_value=Path("R:/")), patch.object(
                wizard_module, "installed_receipt", return_value=False), patch.object(
                wizard_module, "restored_receipt", return_value=True), patch.object(
                wizard_module.messagebox, "askyesno", return_value=True):
            demo.next.invoke()
        shot("02b-prepare-backup-stick")
        prepare, ready, _ = pending.pop()
        with patch.object(demo, "make_inputs", return_value=(output, output, manifest)), patch.object(
                wizard_module, "find_stick", return_value=mock_stick), patch.object(
                wizard_module, "stick_root", return_value=volume), patch.object(
                wizard_module, "restored_receipt", return_value=True), patch.object(
                wizard_module, "format_stick", return_value=mock_stick) as formatter:
            ready(prepare(None))
        formatter.assert_called_once_with(mock_stick)
        assert (receipts / "job").read_text() == "owner-backup"
        shot("02c-backup-listener-start")
        pending.pop()  # The standalone FEL mock below tests the shared connection worker.
        demo.fel_event("listening")
        shot("02d-backup-connect")
        demo.fel_event("transfer")
        shot("02e-backup-fel")
        demo.installing()
        assert demo.steps["text"].startswith("STEP 2 OF 7")
        shot("02f-backup-on-mini")
        demo.receipt(volume, "exit=0")
        shot("02g-backup-returned")
        copy, ready, _ = pending.pop()
        with patch.object(wizard_module, "checked_worker") as imported:
            ready(copy(None))
        assert imported.call_args.args[0][1] == volume / wizard_module.BACKUP_JOB / "backup"
        assert demo.factory_backup == demo.archive and demo.backup_stick == mock_stick["Identity"]
        shot("03-owner-build")
        build, ready, _ = pending.pop()
        with patch.object(wizard_module, "prepare_games", return_value=build_result) as mocked:
            ready(build(None))
        assert demo.owner_games == build_result
        assert mocked.call_args.args[1] == {"vf2": Path("vf2.zip"), "daytona": Path("daytona.zip")}
        assert mocked.call_args.kwargs["archive"] == demo.archive
        assert demo.chosen == mock_stick["Identity"]
        shot("03c-prepare-install")
        prepare, ready, _ = pending.pop()
        sums = volume / wizard_module.BACKUP_JOB / "backup/SHA256SUMS"
        sums.parent.mkdir(parents=True, exist_ok=True)
        demo.archive.mkdir(parents=True, exist_ok=True)
        sums.write_bytes(b"mock manifest")
        (demo.archive / "SHA256SUMS").write_bytes(sums.read_bytes())
        install_job = output / "mock-install-job"
        install_job.mkdir()

        def check_inputs(*_args, **_kwargs):
            target = install_job / "stage" / wizard_module.INSTALL / "target"
            target.mkdir(parents=True)
            (target / "nandc.img").write_bytes(b"base")

        def owner_splash(*args):
            target = args[-1]
            target.mkdir()
            (target / "nandc.img").write_bytes(b"centered")
            return {"nandc": wizard_module.OWNER_CENTER_C}

        with patch.object(demo, "make_inputs", return_value=(install_job, install_job, manifest)), patch.object(
                wizard_module, "prepare_boot") as boot, patch.object(
                wizard_module, "check_inputs", side_effect=check_inputs), patch.object(
                wizard_module, "stage_games") as games, patch.object(
                wizard_module, "install_menu_art") as art, patch.object(
                wizard_module, "build_owner_splash", side_effect=owner_splash), patch.object(
                wizard_module, "stage_verified_backup") as backup, patch.object(
                wizard_module, "find_stick", return_value=mock_stick), patch.object(
                wizard_module, "stick_root", return_value=volume), patch.object(
                wizard_module, "installed_receipt", return_value=False), patch.object(
                wizard_module, "restored_receipt", return_value=False), patch.object(
                wizard_module, "format_stick") as formatter, patch.object(
                wizard_module, "copy_stage") as staged:
            ready(prepare(None))
        boot.assert_called_once()
        games.assert_called_once()
        art.assert_called_once()
        backup.assert_called_once_with(demo.factory_backup, install_job / "stage")
        staged.assert_called_once_with(install_job / "stage", volume, False, reinstall=False)
        formatter.assert_not_called()
        pending.pop()
        shot("04-install-starting")

    result = subprocess.run(backend(["run-kit-arm.py", manifest, output / "mock-fel.txt", "--mock"]),
                            capture_output=True, text=True, check=True)
    assert "LISTENING (mock)" in result.stdout and "PASS six mock RAM-transfer commands" in result.stdout
    with patch.object(demo, "process", Mock()) as worker, patch.object(
            wizard_module.messagebox, "askyesno", return_value=True):
        demo.fel_event("driver-consent")
    worker.stdin.write.assert_called_once_with("install\n")
    worker.stdin.flush.assert_called_once_with()
    demo.fel_event("driver-install")
    shot("04b-driver-prestage")
    demo.fel_event("listening")
    shot("05-install-connect")
    demo.fel_event("transfer")
    shot("06-install-transfer")
    demo.installing()
    shot("07-installing")
    journal = volume / wizard_module.INSTALL / "journal"
    journal.write_text("committed\n")
    with patch.object(wizard_module, "installed_receipt", return_value=True), patch.object(
            wizard_module, "clear_completed_reinstall"), patch.object(
            demo, "work", side_effect=lambda *args: pending.append(args)):
        demo.receipt(volume, "exit=0")
        assert demo.steps["text"].startswith("STEP 6 OF 7")
        shot("08-verify-install")
        verify, ready, _ = pending.pop()
        ready(verify(None))
    assert demo.steps["text"].startswith("STEP 7 OF 7")
    shot("09-install-done")
    demo.directory = original_directory
    demo.work = lambda *_: None
    demo.restore()
    shot("10a-restore-search")
    demo.restore_archives([demo.archive])
    shot("10-restore-selection")
    demo.inputs = (manifest,)
    demo.work = lambda *_: None
    with patch.object(wizard_module, "stick_root", return_value=volume), patch.object(wizard_module, "installed_receipt", return_value=True), \
         patch.object(wizard_module.messagebox, "askyesno", return_value=True) as confirmation:
        demo.confirm_restore()
    assert "in one connection" in confirmation.call_args.args[1]
    shot("11-restore-checking")
    demo.action = "owner-restore"
    demo.arm()
    shot("12-restore-starting")
    demo.fel_event("listening")
    shot("13-restore-connect")
    demo.fel_event("transfer")
    shot("14-restore-transfer")
    demo.installing()
    shot("15-restoring")
    (receipts / "owner-restore.journal").write_text("factory-restored\n")
    demo.receipt(volume, "exit=0")
    shot("16-restore-done")
    (receipts / "factory-restored").unlink()
    (receipts / "owner-restore.journal").write_text("nandc-verified\n")
    demo.restore_archives([demo.archive])
    with patch.object(wizard_module, "stick_root", return_value=volume), patch.object(wizard_module, "installed_receipt", return_value=True), \
         patch.object(wizard_module.messagebox, "askyesno", return_value=True) as confirmation:
        demo.confirm_restore()
    assert "interrupted" in confirmation.call_args.args[1]
    demo.action = "owner-restore-B"
    demo.fel_event("listening")
    shot("17-recovery-connect")
    demo.installing()
    shot("18-recovery-progress")
    demo.receipt(volume, "exit=0")
    shot("19-recovery-done")
    demo.action = "owner-install"
    demo.page = 2
    demo.fel_failed("Mock connection timed out.")
    shot("20-connection-error")
    demo.done("Move the stick from this PC to the Mini’s 2P port to use the new release.",
              title="Stick updated")
    shot("21-stick-updated")
    diagnostics = {
        "ACM-CFW kit": (True, "Owner kit ZIP"),
        "Virtua Fighter 2 (vf2.zip, Version 2.1) · MAME 0.289": (False, "This looks like another revision (32 of 36 files match). Add the required vf2 parent set."),
        "Daytona USA (daytona.zip, Revision A) · MAME 0.289": (False, "Missing epr-14869c.25 from MAME's model1io device. Add model1io.zip from the same romset."),
    }
    demo.preflight_result((diagnostics, None))
    shot("22-missing-io-and-wrong-revision")
    diagnostics["Daytona USA (daytona.zip, Revision A) · MAME 0.289"] = (
        False, "Damaged or unreadable file: epr-14869c.25. Replace it with a verified copy."
    )
    demo.preflight_result((diagnostics, None))
    shot("23-damaged-rom")
    from wizard_preflight import KIT_HELP
    demo.preflight_result(({key: (ok, detail) for key, ok, detail in (
        ("ACM-CFW kit", False, KIT_HELP),
        ("Virtua Fighter 2 (vf2.zip, Version 2.1) · MAME 0.289", True, "36 files verified. 0.287+ if files match."),
        ("Daytona USA (daytona.zip, Revision A) · MAME 0.289", True, "35 files verified. 0.287+ if files match."),
        ("Setup files", True, "Included"),
        ("Backup space", True, "The backup will be saved beside Setup."),
    )}, None))
    shot("24-missing-kit")
    actions = next(frame for frame in demo.body.winfo_children()
                   if any(isinstance(child, wizard_module.ttk.Button) for child in frame.winfo_children()))
    downloads = [button for button in actions.winfo_children() if button.cget("text") == "Open download page"]
    assert len(downloads) == 1
    with patch.object(wizard_module.webbrowser, "open") as opened:
        downloads[0].invoke()
    opened.assert_called_once_with(wizard_module.KIT_RELEASE_URL)
    assert not demo.scrollbar.winfo_ismapped(), "Missing-kit preflight scrolls"
    root.destroy()
