"""Windows Astro City Mini owner setup."""
import hashlib
import queue
import runpy
import subprocess
import sys
import tempfile
import threading
import tkinter as tk
from pathlib import Path
from tkinter import filedialog, messagebox, ttk

from owner_workflow import (
    INSTALL, check_inputs, copy_stage, eligible_sticks, find_stick,
    format_stick, installed_receipt, set_job,
)
from owner_payload import materialize
from setup_image import ROOT

POSITION = (
    "Move the stick to the Mini's 2P port. Unplug the Mini's cable from the PC. "
    "Leave the Mini switch ON and click Next."
)
WAIT = "Wait for DONE - UNPLUG on the Mini. The estimate is shown on its screen."
COMPLETE = "Setup complete. With the stick inserted, the Mini has the enhanced menu. Without it, it boots the stock menu."


def backend(argv):
    if getattr(sys, "frozen", False):
        return [sys.executable, "--worker", *map(str, argv)]
    return [sys.executable, "-u", str(ROOT / argv[0]), *map(str, argv[1:])]


def worker_entry():
    script = sys.argv[2]
    if script not in ("prepare-kit-ram-test.py", "run-kit-arm.py", "archive-maintenance-dump.py"):
        raise SystemExit("Unknown setup worker.")
    sys.argv = [script, *sys.argv[3:]]
    runpy.run_path(str(ROOT / script), run_name="__main__")


def main():
    root = tk.Tk()
    root.title("Astro City Mini Setup")
    box = ttk.Frame(root, padding=16)
    box.grid(sticky="nsew")
    box.columnconfigure(1, weight=1)
    root.columnconfigure(0, weight=1)
    fields = {}
    for row, (label, picker) in enumerate((
        ("ACM-CFW kit", filedialog.askdirectory),
        ("VF2 ROM ZIP", filedialog.askopenfilename),
        ("Daytona ROM ZIP", filedialog.askopenfilename),
        ("Release payload", filedialog.askdirectory),
    )):
        field = tk.StringVar()
        fields[label] = field
        ttk.Label(box, text=label).grid(row=row, column=0, sticky="w", pady=4)
        ttk.Entry(box, textvariable=field, width=55).grid(row=row, column=1, sticky="ew", padx=8)
        ttk.Button(box, text="Browse", command=lambda f=field, p=picker: f.set(p() or f.get())).grid(row=row, column=2)
    bundled_release = Path(sys.executable).parent / "usb-release"
    if (bundled_release / "boot/batocera").is_file():
        fields["Release payload"].set(str(bundled_release))

    device = ttk.Combobox(box, state="readonly", width=55)
    device.grid(row=5, column=1, sticky="ew", padx=8)
    ttk.Label(box, text="USB stick").grid(row=5, column=0, sticky="w")
    status = tk.StringVar(value="Select the inputs and a removable USB stick.")
    ttk.Label(box, textvariable=status, wraplength=550).grid(row=6, column=0, columnspan=3, sticky="w", pady=12)
    cache = Path(tempfile.mkdtemp(prefix="acm-owner-"))
    sticks = []
    active = {}
    buttons = []

    def refresh():
        try:
            sticks[:] = eligible_sticks()
            device["values"] = [f"{s['Letter']}: {s['Model']} ({s['Size']/1024**3:.1f} GiB)" for s in sticks]
            device.set("")
            if len(sticks) == 1:
                device.current(0)
        except Exception as error:
            status.set(f"USB discovery failed. {error}")

    def chosen():
        if device.current() < 0:
            raise ValueError("Select a removable USB stick.")
        stick = find_stick(sticks[device.current()]["Identity"])
        return stick, Path(f"{stick['Letter']}:/")

    def background(label, work, done):
        messages = queue.Queue()
        status.set(label)
        for button in buttons:
            button.state(["disabled"])

        def job():
            try:
                messages.put(("done", work(lambda text: messages.put(("status", text)))))
            except Exception as error:
                messages.put(("error", str(error)))

        def poll():
            try:
                event, value = messages.get_nowait()
            except queue.Empty:
                root.after(80, poll)
                return
            if event == "status":
                status.set(value)
                root.after(80, poll)
                return
            for button in buttons:
                button.state(["!disabled"])
            if event == "error":
                status.set(value)
            else:
                done(value)
        threading.Thread(target=job, daemon=True).start()
        root.after(80, poll)

    def values():
        selected = [entry.get().strip() for entry in fields.values()]
        if not all(selected):
            raise ValueError("Select the kit, both ZIPs, and the enhanced USB release folder.")
        return tuple(Path(value).resolve() for value in selected)

    def make_manifest(kit, inputs):
        output = Path(tempfile.mkdtemp(prefix="review-parent-", dir=cache)) / "review"
        result = subprocess.run(backend([
            "prepare-kit-ram-test.py", kit, inputs / "u-boot-kit-nandargs.bin",
            inputs / "kit-owner-setup-uramdisk", output,
        ]), capture_output=True, text=True)
        if result.returncode:
            raise ValueError(f"The reviewed local boot files are missing or changed. {result.stderr.strip()}")
        return output / "fel-review.json"

    def prepare(update=False):
        try:
            kit, vf2, daytona, release = values()
            stick, volume = chosen()
            if any(path.anchor.casefold() == volume.anchor.casefold() for path in (kit, vf2, daytona, release)):
                raise ValueError("Keep all setup inputs on the PC drive.")
            if update and not installed_receipt(volume):
                raise ValueError("Select a stick with a completed installation receipt.")
            if not update and installed_receipt(volume):
                raise ValueError("This stick already has a completed installation. Choose Update stick.")
        except (OSError, ValueError) as error:
            status.set(str(error))
            return

        def validate(_):
            stage = Path(tempfile.mkdtemp(prefix="stage-", dir=cache))
            inputs = stage.parent / (stage.name + "-generated")
            materialize(kit, ROOT / "owner-assets", inputs)
            check_inputs(kit, vf2, daytona, release, inputs / INSTALL, stage)
            return stage, None if update else make_manifest(kit, inputs)

        def checked(result):
            stage, manifest = result
            if not update and not messagebox.askyesno(
                "Erase this drive",
                f"Erase {stick['Letter']}: {stick['Model']} ({stick['Size']/1024**3:.1f} GiB) and format it as FAT32?",
                default="no",
            ):
                status.set("USB preparation canceled.")
                return

            def write(_):
                latest = find_stick(stick["Identity"])
                destination = Path(f"{latest['Letter']}:/") if update else format_stick(stick)
                copy_stage(stage, destination, update)
                return manifest

            def ready(manifest):
                if update:
                    status.set("Stick updated and verified. Put it back in the Mini to use the updated release.")
                else:
                    active.clear()
                    active.update(manifest=manifest, action="owner-install", stick=stick["Identity"])
                    status.set(POSITION)
            background("Preparing and verifying the USB stick…", write, ready)
        background("Validating the kit, ROMs and production inputs…", validate, checked)

    def next_step():
        if "manifest" not in active:
            status.set("Prepare the stick first.")
            return
        if active.get("transfer_done"):
            return
        if active.get("retry_after_transfer") and not messagebox.askyesno(
            "Confirm FEL retry",
            "A previous RAM transfer started. Retry only after checking that the installer is not running, "
            "unplugging the PC end while the Mini switch stays ON.",
            default="no",
        ):
            return

        def transfer(notify):
            receipt = Path(tempfile.mkdtemp(prefix="fel-", dir=cache)) / "receipt.txt"
            command = backend(["run-kit-arm.py", active["manifest"], receipt, "--run"])
            wrote = False
            with subprocess.Popen(command, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True) as child:
                for line in child.stdout:
                    if " LISTENING " in line:
                        notify("Plug in now.")
                    if " TRANSFER START " in line:
                        wrote = True
                        notify("Sending the reviewed boot files. Leave the cable connected.")
                if child.wait():
                    active["retry_after_transfer"] = wrote
                    message = ("A transfer had started. Before retrying, check that the Mini has not reached its installer screen. "
                               if wrote else "The PC did not establish a FEL connection. ")
                    raise ValueError(message + "Unplug the PC end with the Mini switch ON, then click Next to retry. "
                                     f"Technical log: {receipt}")
            active.pop("retry_after_transfer", None)
            return active["action"]

        def sent(action):
            active["transfer_done"] = True
            if action == "owner-install":
                status.set(WAIT + " Then unplug it and move the stick back to the PC.")
                watch_return()
            elif action == "owner-restore-C":
                status.set(WAIT + " Then verify stock boot without the stick. Unplug the Mini, return the stick to the PC, and choose Restore factory to continue.")
            else:
                status.set(WAIT + " Then boot without the stick and check the stock menu.")
        background("Starting the FEL listener…", transfer, sent)

    def watch_return():
        if active.get("watching"):
            return
        active["watching"] = True
        outcome = queue.Queue()
        identity = active["stick"]

        def probe():
            try:
                row = find_stick(identity)
            except (OSError, ValueError, subprocess.SubprocessError):
                outcome.put(None)
            else:
                volume = Path(f"{row['Letter']}:/")
                outcome.put(volume if (volume / "vf2/maint/owner-install.log").is_file() else None)

        def poll():
            if active.get("action") != "owner-install" or active.get("stick") != identity:
                active.pop("watching", None)
                return
            try:
                volume = outcome.get_nowait()
            except queue.Empty:
                root.after(100, poll)
                return
            active.pop("watching", None)
            if volume is None:
                root.after(2000, watch_return)
            else:
                import_backup(volume)

        threading.Thread(target=probe, daemon=True).start()
        root.after(100, poll)

    def import_backup(volume):
        try:
            if not installed_receipt(volume):
                log = volume / "vf2/maint/owner-install.log"
                if log.is_file() and log.read_text().splitlines()[-1:] == ["exit=12"]:
                    raise ValueError("The Mini's boot partitions did not match a supported factory or production pair. Setup refused the NAND write.")
                raise ValueError("A completed installer receipt was not found on this stick.")
            if (volume / INSTALL / "journal").read_text().splitlines()[-1:] == ["already-installed"]:
                status.set(COMPLETE + " The Mini already had the production install. Keep your original factory backup.")
                return
            parent = filedialog.askdirectory(title="Choose a PC folder for the NAND backup")
            if not parent:
                status.set("Backup import paused. Use Refresh to resume it.")
                return
            archive = Path(parent) / ("Astro City Mini backup " + cache.name.rsplit("-", 1)[-1])
        except (OSError, ValueError) as error:
            status.set(str(error))
            return

        def copy(_):
            backup = volume / INSTALL / "backup"
            subprocess.run(backend(["archive-maintenance-dump.py", backup, archive]), check=True)
            if not (archive / "pc-verified").is_file():
                raise ValueError("The PC archive did not verify.")
            return archive

        def complete(path):
            active["archive"] = path
            status.set(COMPLETE + f" Verified backup: {path}")
        background("Copying and verifying the factory backup on the PC…", copy, complete)

    def restore():
        try:
            _, volume = chosen()
            if not installed_receipt(volume):
                raise ValueError("Select the installed stick and its verified backup.")
            kit = Path(fields["ACM-CFW kit"].get()).resolve()
            path = active.get("archive") or filedialog.askdirectory(title="Select the verified PC archive")
            if not path:
                return
            archive = Path(path)
            ready_c = volume / "vf2/maint/owner-restore-C.log"
            if ready_c.exists() and ready_c.read_text().splitlines()[-1:] != ["exit=0"]:
                raise ValueError("The previous factory C restore did not verify.")
            action = "owner-restore-B" if ready_c.exists() else "owner-restore-C"
            if (volume / f"vf2/maint/{action}.log").exists():
                raise ValueError("This restore action already has a receipt.")
            prompt = ("Confirm the mixed boot reached the stock menu without the stick. Restore factory NAND B?"
                      if ready_c.exists() else "Restore factory NAND C? The next step checks stock boot before restoring NAND B.")
            if not messagebox.askyesno("Restore factory", prompt, default="no"):
                return
        except (OSError, ValueError) as error:
            status.set(str(error))
            return

        def arm(_):
            inputs = Path(tempfile.mkdtemp(prefix="restore-", dir=cache)) / "generated"
            materialize(kit, ROOT / "owner-assets", inputs)
            manifest = make_manifest(kit, inputs)
            tested = subprocess.run(backend(["archive-maintenance-dump.py", archive, "--verify-only"]),
                                    capture_output=True, text=True)
            if tested.returncode:
                raise ValueError("The factory backup on the PC failed verification.")
            reviewed = (archive / "pc-verified").read_bytes()
            actual = (volume / INSTALL / "backup/SHA256SUMS").read_bytes()
            if reviewed.strip() != hashlib.sha256(actual).hexdigest().encode("ascii"):
                raise ValueError("The PC archive does not match the backup on this stick.")
            (volume / "vf2/maint/pc-verified").write_bytes(reviewed)
            set_job(volume, action)
            return manifest

        def ready(manifest):
            active.clear()
            active.update(manifest=manifest, action=action)
            status.set(POSITION)
        background("Preparing the approved restore action…", arm, ready)

    def refresh_or_import():
        refresh()
        if active.get("action") == "owner-install" and not active.get("archive"):
            watch_return()

    refresh_button = ttk.Button(box, text="Refresh", command=refresh_or_import)
    refresh_button.grid(row=5, column=2)
    controls = ttk.Frame(box)
    controls.grid(row=7, column=0, columnspan=3, sticky="e")
    for title, action in (
        ("Prepare", prepare), ("Update stick", lambda: prepare(True)), ("Next", next_step),
        ("Restore factory", restore),
    ):
        button = ttk.Button(controls, text=title, command=action)
        button.pack(side="left", padx=3)
        buttons.append(button)
    refresh()
    root.mainloop()


if __name__ == "__main__":
    if sys.argv[1:2] == ["--worker"]:
        worker_entry()
    elif sys.argv[1:2] == ["--derive-inputs"] and len(sys.argv) == 4:
        materialize(Path(sys.argv[2]), ROOT / "owner-assets", Path(sys.argv[3]))
    else:
        main()
