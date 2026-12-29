"""Page-based Windows Setup for the Astro City Mini."""
import hashlib
import os
from pathlib import Path
import queue
import re
import runpy
import subprocess
import sys
import tempfile
import threading
import tkinter as tk
import webbrowser
from tkinter import messagebox, ttk
from datetime import date
import ctypes

from owner_boot import prepare_boot
from owner_games import prepare_games, stage_games
from owner_menu_art import install_menu_art
from owner_payload import materialize, OWNER_CENTER_C
from owner_splash import build as build_owner_splash, verify_backup
from owner_workflow import (
    BACKUP_JOB, INSTALL, check_inputs, clear_completed_reinstall, copy_stage, eligible_sticks, find_stick,
    format_stick, installed_receipt, mark_factory_restored, prepare_reinstall, restored_receipt, set_job,
    stage_backup_session, stage_verified_backup,
)
from setup_image import ROOT
from wizard_preflight import BACKUP_PREFIX, KIT_RELEASE_URL, scan


STEPS = ("Preflight", "USB stick", "Connect", "Install", "Backup", "Done")
SETUP = Path(sys.executable if getattr(sys, "frozen", False) else __file__).resolve().parent


def backend(argv):
    if getattr(sys, "frozen", False):
        return [sys.executable, "--worker", *map(str, argv)]
    script_root = ROOT.parent if argv[0] == "generate-tgp.py" else ROOT
    return [sys.executable, "-u", str(script_root / argv[0]), *map(str, argv[1:])]


def worker_entry():
    script = sys.argv[2]
    if script not in ("prepare-kit-ram-test.py", "run-kit-arm.py", "archive-maintenance-dump.py", "generate-tgp.py"):
        raise SystemExit("Unknown setup worker.")
    sys.argv = [script, *sys.argv[3:]]
    runpy.run_path(str(ROOT / script), run_name="__main__")


def checked_worker(args):
    result = subprocess.run(backend(args), capture_output=True, text=True)
    if result.returncode:
        raise ValueError((result.stderr or result.stdout).strip())


def stick_root(stick):
    return Path(f"{stick['Letter']}:/")


def next_archive(directory):
    name = f"{BACKUP_PREFIX}{date.today().isoformat()}"
    path = directory / name
    suffix = 2
    while path.exists():
        path = directory / f"{name} ({suffix})"
        suffix += 1
    return path


def aware_window():
    if sys.platform == "win32":
        try:
            ctypes.windll.user32.SetProcessDpiAwarenessContext(ctypes.c_void_p(-4))
        except AttributeError:
            ctypes.windll.user32.SetProcessDPIAware()
    return tk.Tk()


def window_size(root, screen=None):
    scaling = max(1, float(root.tk.call("tk", "scaling")) / (96 / 72))
    screen_width, screen_height = screen or (root.winfo_screenwidth(), root.winfo_screenheight())
    return min(round(760 * scaling), screen_width - 60), min(round(575 * scaling), screen_height - 95)


PLAY_INSTRUCTIONS = (
    "To play, move the stick from this PC to the Mini’s 2P port. With the Mini switch ON, "
    "plug the Mini’s cable into this PC or a USB charger. Without the stick, it starts the stock menu."
)


class Setup:
    def __init__(self, root, directory=SETUP):
        self.root = root
        self.directory = directory
        self.cache = Path(tempfile.mkdtemp(prefix="acm-owner-"))
        self.page = 0
        self.serial = 0
        self.busy = False
        self.inputs = None
        self.rows = {}
        self.selected = tk.StringVar()
        self.archive_choice = tk.StringVar()
        self.sticks = []
        self.chosen = None
        self.manifest = None
        self.archive = None
        self.action = "owner-install"
        self.factory_backup = None
        self.backup_planned = False
        self.backup_stick = None
        self.used_preverified_backup = False
        self.process = None
        self.owner_games = None
        self.transfer_started = False
        self.connect_only = False
        self.polling = False
        self.root.title("Astro City Mini Setup")
        width, height = window_size(root)
        self.root.geometry(f"{width}x{height}")
        self.root.minsize(min(530, width), min(400, height))
        self.root.protocol("WM_DELETE_WINDOW", self.cancel)
        style = ttk.Style(root)
        style.theme_use("clam")
        style.configure(".", font=("Segoe UI", 11))
        style.configure("Title.TLabel", font=("Segoe UI Semibold", 25), foreground="#142742")
        style.configure("Step.TLabel", font=("Segoe UI Semibold", 10), foreground="#315f9e")
        style.configure("Good.TLabel", foreground="#156644")
        style.configure("Bad.TLabel", foreground="#a02636")
        style.configure("TButton", padding=(13, 7))
        style.configure("Next.TButton", foreground="white", background="#244c85")
        style.map("Next.TButton", background=[("disabled", "#8896aa"), ("active", "#3764a4")])
        frame = ttk.Frame(root, padding=(28, 20))
        frame.pack(fill="both", expand=True)
        self.steps = ttk.Label(frame, style="Step.TLabel")
        self.steps.pack(anchor="w")
        ttk.Separator(frame).pack(fill="x", pady=(10, 12))
        self.nav = ttk.Frame(frame)
        self.nav.pack(side="bottom", fill="x")
        ttk.Separator(frame).pack(side="bottom", fill="x", pady=(8, 12))
        region = ttk.Frame(frame)
        region.pack(fill="both", expand=True)
        self.canvas = tk.Canvas(region, highlightthickness=0, background=style.lookup("TFrame", "background"))
        self.canvas.pack(side="left", fill="both", expand=True)
        self.scrollbar = ttk.Scrollbar(region, orient="vertical", command=self.canvas.yview)
        self.canvas.configure(yscrollcommand=self.scrollbar.set)
        self.body = ttk.Frame(self.canvas)
        self.view = self.canvas.create_window(0, 0, window=self.body, anchor="nw")
        self.canvas.bind("<Configure>", self.fit_body)
        self.body.bind("<Configure>", self.refresh_scroll)
        self.root.bind("<MouseWheel>", lambda event: self.canvas.yview_scroll(-event.delta // 120, "units"))
        self.wrap_labels = []
        self.back = ttk.Button(self.nav, text="Back")
        self.back.pack(side="left")
        self.cancel_button = ttk.Button(self.nav, text="Cancel", command=self.cancel)
        self.cancel_button.pack(side="right")
        self.next = ttk.Button(self.nav, text="Next", style="Next.TButton")
        self.next.pack(side="right", padx=8)

    def fit_body(self, event):
        self.canvas.itemconfigure(self.view, width=event.width)
        for label in self.wrap_labels:
            label.configure(wraplength=max(120, event.width - 14))

    def refresh_scroll(self, _event=None):
        self.canvas.configure(scrollregion=self.canvas.bbox("all"))
        if self.body.winfo_reqheight() > self.canvas.winfo_height() + 1:
            self.scrollbar.pack(side="right", fill="y")
        elif self.scrollbar.winfo_ismapped():
            self.scrollbar.pack_forget()

    def show(self, step, title, summary, forward=None, back=None, next_text="Next", locked=False):
        self.page = step
        self.serial += 1
        for child in self.body.winfo_children():
            child.destroy()
        self.wrap_labels.clear()
        self.scrollbar.pack_forget()
        self.canvas.yview_moveto(0)
        restoring = self.action == "restore-choice" or self.action.startswith("owner-restore")
        backup_flow = self.backup_planned or self.backup_stick is not None
        if restoring:
            self.steps["text"] = "RESTORE FACTORY"
        elif self.action == "owner-backup":
            self.steps["text"] = "STEP 2 OF 7  \u00b7  BACK UP YOUR MINI"
        else:
            number = step + 1 + int(backup_flow and step > 0)
            total = 7 if backup_flow else 6
            label = "VERIFY INSTALL" if self.used_preverified_backup and step == 4 else STEPS[step].upper()
            self.steps["text"] = f"STEP {number} OF {total}  \u00b7  {label}"
        self.label(title, (0, 0), "Title.TLabel")
        if summary:
            self.label(summary, (7, 12))
        self.next.configure(text=next_text, command=forward or (lambda: None),
                            state="normal" if forward else "disabled")
        self.back.configure(command=back or (lambda: None), state="normal" if back else "disabled")
        self.cancel_button.configure(state="disabled" if locked else "normal")
        if step == 5:
            self.back.pack_forget()
            self.cancel_button.pack_forget()
        else:
            if not self.back.winfo_manager():
                self.back.pack(side="left")
            if not self.cancel_button.winfo_manager():
                self.cancel_button.pack(side="right", before=self.next)

    def label(self, text, pady=(3, 6), style="TLabel"):
        label = ttk.Label(self.body, text=text, wraplength=max(120, self.canvas.winfo_width() - 14),
                          justify="left", style=style)
        label.pack(anchor="w", pady=pady)
        self.wrap_labels.append(label)
        return label

    def progress(self, variable=None):
        if variable is None:
            widget = ttk.Progressbar(self.body, mode="indeterminate", length=425)
            widget.start(15)
        else:
            widget = ttk.Progressbar(self.body, maximum=100, variable=variable, length=425)
        widget.pack(anchor="w", pady=10)

    def open_folder(self, path):
        os.startfile(str(path))

    def work(self, job, finished, on_error=None, on_event=None):
        messages = queue.Queue()
        self.busy = True

        def worker():
            try:
                result = job(lambda value: messages.put(("event", value)))
            except (Exception, SystemExit) as error:
                messages.put(("error", str(error)))
            else:
                messages.put(("finish", result))

        def poll():
            try:
                kind, value = messages.get_nowait()
            except queue.Empty:
                self.root.after(60, poll)
                return
            if kind == "event":
                if on_event:
                    on_event(value)
                self.root.after(0, poll)
                return
            self.busy = False
            if kind == "finish":
                finished(value)
            else:
                (on_error or (lambda error: self.error("Setup stopped", error, self.welcome)))(value)
        threading.Thread(target=worker, daemon=True).start()
        self.root.after(60, poll)

    def error(self, heading, reason, retry, action="Try again"):
        self.show(self.page, heading, reason, retry, self.welcome, action)

    def welcome(self):
        if not self.busy:
            self.action = "owner-install"
            self.show(0, "Set up your Astro City Mini",
                      "Allow about 10 minutes. Have a removable USB stick of 2 GB or more and the Mini's USB data cable ready. "
                      "For the Astro City Mini only (not the Mini V or Egret II Mini).")
            self.label(f"Checking {self.directory}")
            self.progress()
            def check(_):
                scratch = Path(tempfile.mkdtemp(prefix="scan-", dir=self.cache))
                return scan(self.directory, scratch)
            self.work(check, self.preflight_result)

    def preflight_result(self, result):
        self.rows, self.inputs = result
        ready = all(ok for ok, _ in self.rows.values())
        self.backup_planned = (self.directory / "owner-build").is_dir() and not any(
            (candidate / "pc-verified").is_file() for candidate in self.directory.glob(BACKUP_PREFIX + "*"))
        self.show(
            0, "Set up your Astro City Mini", "",
            self.begin_owner_setup if ready else None,
        )
        self.label(
            "For the Astro City Mini only (not the Mini V or Egret II Mini).\n"
            "A USB stick of 2 GB or more.\n"
            "MAME 0.289 ROMs: vf2.zip, daytona.zip (+ model1io.zip if needed).",
            (7, 7),
        )
        if not ready:
            self.label("Put these files in the same folder as AstroCityMiniSetup.exe:", (3, 0))
            self.label(str(self.directory), (0, 3))
        actions = ttk.Frame(self.body)
        actions.pack(anchor="w", pady=(0, 3))
        ttk.Button(actions, text="Open folder", command=lambda: self.open_folder(self.directory)).pack(side="left")
        ttk.Button(actions, text="Check again", command=self.welcome).pack(side="left", padx=8)
        ttk.Button(actions, text="Restore factory", command=self.restore).pack(side="left")
        if not self.rows.get("ACM-CFW kit", (True, ""))[0]:
            ttk.Button(actions, text="Open download page",
                       command=lambda: webbrowser.open(KIT_RELEASE_URL)).pack(side="left", padx=(8, 0))
        if not ready:
            self.label("Leave the ZIPs zipped. Don't extract them.", (0, 3))
        for name, (ok, detail) in self.rows.items():
            self.label(f"{'✓' if ok else '✕'}  {name} · {detail}", (1, 2),
                       "Good.TLabel" if ok else "Bad.TLabel")

    def find_factory_backup(self):
        for candidate in sorted(self.directory.glob(BACKUP_PREFIX + "*"), reverse=True):
            try:
                verify_backup(candidate)
            except (OSError, ValueError):
                continue
            return candidate
        return None

    def begin_owner_setup(self):
        if not (self.directory / "owner-build").is_dir():
            self.prepare_owner_games()
            return

        def ready(archive):
            self.factory_backup = archive
            self.backup_planned = archive is None
            if archive is None:
                self.backup_usb()
            else:
                self.prepare_owner_games()

        self.show(0, "Checking for a factory backup", "Keep the Mini unplugged from this PC.", locked=True)
        self.progress()
        self.work(lambda _: self.find_factory_backup(), ready, lambda error: self.error(
            "The factory backup could not be checked", error, self.welcome, "Check again"))

    def backup_usb(self):
        self.action = "owner-backup"
        self.selected.set("")
        self.show(1, "Back up your Mini",
                  "Keep the Mini unplugged. Connect the USB stick to this PC and select it. "
                  "Setup will erase this stick once, then use it to copy and verify the factory backup.",
                  back=self.welcome)
        self.stick_list = ttk.Frame(self.body)
        self.stick_list.pack(fill="x")
        self.refresh_sticks(self.serial)

    def confirm_backup(self):
        stick = self.selected_stick()
        volume = stick_root(stick)
        if any(path.resolve().anchor.casefold() == volume.anchor.casefold()
               for path in (*self.inputs, self.directory)):
            self.error("Choose another stick", "Keep Setup and its inputs on the PC drive.", self.backup_usb)
            return
        prior = volume / BACKUP_JOB
        if (prior / "journal").is_file() and (prior / "journal").read_text().splitlines()[-1:] == ["backup-verified"]:
            self.chosen = stick["Identity"]
            self.import_factory_backup(volume)
            return
        if installed_receipt(volume) or restored_receipt(volume):
            self.error("Choose a spare stick", "This stick already has an installation or restore receipt.",
                       self.backup_usb)
            return
        if not messagebox.askyesno("Erase this drive for the backup?",
                                   f"{stick['Letter']}: {stick['Model']}. All files will be erased.", default="no"):
            return
        self.show(1, "Preparing the backup stick",
                  "Leave the stick at this PC and keep the Mini unplugged.", locked=True)
        self.progress()

        def prepare(_):
            _, _, manifest = self.make_inputs()
            current = find_stick(stick["Identity"])
            current_volume = stick_root(current)
            if installed_receipt(current_volume) or restored_receipt(current_volume):
                raise ValueError("The stick status changed. Select it again.")
            formatted = format_stick(current)
            stage_backup_session(stick_root(formatted))
            return formatted["Identity"], manifest

        def ready(result):
            self.chosen, self.manifest = result
            self.arm()

        self.work(prepare, ready, lambda error: self.error(
            "The backup stick could not be prepared", error, self.backup_usb, "Choose a stick"))

    def prepare_owner_games(self):
        self.owner_games = None
        if not (self.directory / "owner-build").is_dir():
            self.usb()
            return
        self.show(1 if self.backup_stick else 0, "Preparing VF2 and Daytona for your Mini",
                  "This takes about a minute on most PCs.", back=self.welcome)
        self.progress()

        def build(_):
            roms = {"vf2": self.inputs[1], "daytona": self.inputs[2]}
            return prepare_games(self.directory, roms, self.cache / "owner-games",
                                 lambda source, output: checked_worker(["generate-tgp.py", source, output]),
                                 archive=self.factory_backup)

        def ready(games):
            self.owner_games = games
            self.usb()

        self.work(build, ready, lambda error: self.error(
            "The game binaries could not be prepared", error, self.welcome, "Check again"))

    def usb(self):
        self.action = "owner-install"
        if self.backup_stick is not None:
            self.prepare_install_stick(self.backup_stick, prepared=True)
            return
        self.selected.set("")
        self.show(1, "Choose your USB stick",
                  "Use a removable USB stick of 2 GB or more. A fresh install erases the stick and uses up to 8 GiB.",
                  back=self.welcome)
        self.stick_list = ttk.Frame(self.body)
        self.stick_list.pack(fill="x")
        self.refresh_sticks(self.serial)

    def refresh_sticks(self, serial):
        if serial != self.serial:
            return
        result = queue.Queue()
        def find():
            try:
                sticks = eligible_sticks()
                result.put([s for s in sticks if 2*1024**3 <= s["PartitionSize"] <= 32*1024**3])
            except (OSError, ValueError, subprocess.SubprocessError):
                result.put([])
        def update():
            if self.serial != serial:
                return
            try:
                sticks = result.get_nowait()
            except queue.Empty:
                self.root.after(80, update)
                return
            self.draw_sticks(sticks)
            self.root.after(1500, lambda: self.refresh_sticks(serial))
        threading.Thread(target=find, daemon=True).start()
        self.root.after(80, update)

    def draw_sticks(self, sticks):
        self.sticks = sticks
        for child in self.stick_list.winfo_children():
            child.destroy()
        identities = [s["Identity"] for s in sticks]
        if self.selected.get() not in identities:
            self.selected.set(identities[0] if len(identities) == 1 else "")
        if not sticks:
            ttk.Label(self.stick_list, text="Plug in a removable USB stick of 2 GB or more.").pack(anchor="w")
        for stick in sticks:
            description = f"{stick['Letter']}:   {stick['Model']}   {stick['Size']/1024**3:.1f} GB"
            ttk.Radiobutton(self.stick_list, text=description, value=stick["Identity"], variable=self.selected,
                            command=self.enable_stick_next).pack(anchor="w", pady=6)
        self.enable_stick_next()

    def enable_stick_next(self):
        action = {"restore-choice": self.confirm_restore, "owner-backup": self.confirm_backup}.get(
            self.action, self.confirm)
        self.next.configure(state="normal" if self.selected.get() else "disabled", command=action)

    def selected_stick(self):
        return next(s for s in self.sticks if s["Identity"] == self.selected.get())

    def make_inputs(self):
        folder = Path(tempfile.mkdtemp(prefix="job-", dir=self.cache))
        kit = self.inputs[0]
        inputs = folder / "inputs"
        materialize(kit, ROOT / "owner-assets", inputs)
        review = folder / "review"
        checked_worker(["prepare-kit-ram-test.py", kit, inputs / "u-boot-kit-nandargs.bin",
                        inputs / "kit-owner-setup-uramdisk", review])
        return folder, inputs, review / "fel-review.json"

    def confirm(self):
        stick = self.selected_stick()
        volume = stick_root(stick)
        if any(path.resolve().anchor.casefold() == volume.anchor.casefold()
               for path in (*self.inputs, self.directory)):
            self.error("Choose another stick", "Setup and its inputs must stay on the PC drive.", self.usb)
            return
        update = installed_receipt(volume)
        reinstall = restored_receipt(volume)
        from_backup_session = stick["Identity"] == self.backup_stick
        if self.factory_backup and (volume / BACKUP_JOB / "backup/SHA256SUMS").is_file():
            from_backup_session = (volume / BACKUP_JOB / "backup/SHA256SUMS").read_bytes() == (
                self.factory_backup / "SHA256SUMS").read_bytes()
        prepared = from_backup_session and not update and not reinstall
        heading = ("Reinstall using this stick?" if reinstall else
                   "Update this stick?" if update else
                   "Install using the prepared backup stick?" if prepared else "Erase this drive?")
        text = f"{stick['Letter']}: {stick['Model']} · {stick['Size']/1024**3:.1f} GB"
        if reinstall:
            text += "\n\nSetup will keep your saves and previous backup and take a fresh factory backup."
        elif update:
            text += "\n\nKeep the saves and factory backup."
        elif prepared:
            text += "\n\nSetup will use the factory backup already saved on this PC."
        else:
            text += "\n\nAll files will be erased."
        if not messagebox.askyesno(heading, text, default="no"):
            return
        self.prepare_install_stick(stick["Identity"], update=update, reinstall=reinstall, prepared=prepared)

    def prepare_install_stick(self, identity, *, update=False, reinstall=False, prepared=False):
        self.chosen = identity
        self.show(1, "Preparing your stick", "Keep the stick connected while Setup writes and verifies the release.", locked=True)
        self.progress()

        def prepare(_):
            folder, inputs, manifest = self.make_inputs()
            stage = folder / "stage"
            stage.mkdir()
            owner_bundle = self.directory / "owner-build"
            local_boot = owner_bundle.is_dir()
            backup = self.factory_backup
            if local_boot:
                if self.owner_games is None:
                    raise ValueError("Prepare the game binaries before writing a stick.")
                if backup is None:
                    raise ValueError("The verified factory backup is needed to build the boot image.")
                prepare_boot(backup, owner_bundle / "boot/batocera.template", stage / "boot/batocera")
            check_inputs(*self.inputs, inputs / INSTALL, stage, local_boot=local_boot)
            if local_boot:
                stage_games(self.owner_games, stage / "vf2/runtime")
                install_menu_art(backup, stage / "vf2/stock/images")
                assets = ROOT / "owner-assets"
                splash = folder / "owner-splash"
                base_c = stage / INSTALL / "target/nandc.img"
                result = build_owner_splash(backup, self.inputs[0], assets, base_c, splash)
                if result["nandc"] != OWNER_CENTER_C:
                    raise ValueError("The owner boot screen does not match the supported release.")
                (splash / "nandc.img").replace(base_c)
                if not update:
                    stage_verified_backup(backup, stage)
            current = find_stick(self.chosen)
            if update and not installed_receipt(stick_root(current)):
                raise ValueError("The verified installation receipt is missing.")
            destination = stick_root(current)
            if reinstall:
                prepare_reinstall(destination)
            elif not update and not prepared:
                if restored_receipt(destination) or installed_receipt(destination):
                    raise ValueError("The stick’s install status changed. Select it again before continuing.")
                current = format_stick(current)
                self.chosen = current["Identity"]
                destination = stick_root(current)
            if prepared and self.backup_stick is not None:
                sums = destination / BACKUP_JOB / "backup/SHA256SUMS"
                if sums.read_bytes() != (backup / "SHA256SUMS").read_bytes():
                    raise ValueError("Reconnect the USB stick that backed up your Mini.")
            if prepared and (installed_receipt(destination) or restored_receipt(destination)):
                raise ValueError("The prepared stick already has an installation receipt.")
            copy_stage(stage, destination, update, reinstall=reinstall)
            if update:
                clear_completed_reinstall(destination)
            return manifest, backup

        def ready(result):
            self.manifest, backup = result
            self.used_preverified_backup = backup is not None and (self.directory / "owner-build").is_dir()
            if update:
                def updated():
                    self.done("Move the stick from this PC to the Mini’s 2P port to use the new release.",
                              title="Stick updated")
                if backup:
                    self.add_menu_art(backup, updated)
                else:
                    updated()
            else:
                self.arm()
        retry_label = "Retry with the backup stick" if self.backup_stick is not None else "Choose a stick"
        self.work(prepare, ready, lambda error: self.error("The stick could not be prepared", error, self.usb, retry_label))

    def arm(self):
        self.transfer_started = False
        self.show(2, "Starting the connection", "Keep the Mini unplugged from this PC until Setup says it is listening. Leave the stick in its current port.")
        self.progress()

        def transfer(notify):
            receipt = Path(tempfile.mkdtemp(prefix="fel-", dir=self.cache)) / "receipt.txt"
            args = ["run-kit-arm.py", self.manifest, receipt, "--run", "--driver-consent"]
            if self.connect_only:
                args.append("--connect-only")
            with subprocess.Popen(backend(args),
                                  stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True) as child:
                self.process = child
                for line in child.stdout:
                    if " LISTENING PID " in line:
                        notify("listening")
                    if " DRIVER CONSENT REQUIRED" in line:
                        notify("driver-consent")
                    if " DRIVER INSTALL START" in line:
                        notify("driver-install")
                    if " TRANSFER START " in line:
                        self.transfer_started = True
                        notify("transfer")
                code = child.wait()
                self.process = None
            if code:
                raise ValueError(f"Connection receipt: {receipt}")
        def complete(_):
            if self.connect_only:
                self.done("The USB driver and A33 BootROM connection passed. Unplug the Mini's USB cable.",
                          title="USB connection verified")
            else:
                self.installing()
        self.work(transfer, complete, self.fel_failed, self.fel_event)

    def fel_event(self, event):
        if event == "driver-consent":
            approved = messagebox.askyesno(
                "Install the USB driver",
                "Install WinUSB for the Astro City Mini in FEL mode? "
                "Keep the Mini unplugged. This one-time Windows change needs administrator permission.",
                default="no")
            if self.process is not None and self.process.stdin is not None:
                self.process.stdin.write("install\n" if approved else "decline\n")
                self.process.stdin.flush()
        elif event == "driver-install":
            self.show(2, "Installing the USB driver",
                      "Approve the Windows administrator prompt. Leave the Mini unplugged until Setup is listening.", locked=True)
            self.progress()
        elif event == "listening":
            self.show(2, "Connect for factory backup" if self.action == "owner-backup" else "Connect the Mini", "")
            self.label("1. Move the stick from this PC to the Mini’s 2P port. "
                       "If it’s already there, leave it in place.", (10, 12))
            self.label("2. With the Mini switch ON, plug the Mini’s cable into this PC. "
                       "If it’s already plugged in, unplug it and plug it back in.", (0, 12))
            self.label("Setup is listening and will continue automatically.", style="Step.TLabel")
        else:
            if self.action == "owner-backup":
                title = "Sending the backup tools"
            elif self.action.startswith("owner-restore"):
                title = "Connecting for factory restore"
            else:
                title = "Sending the installer"
            self.show(2, title,
                      "Keep the Mini’s cable connected to this PC and the stick in the Mini’s 2P port.", locked=True)
            self.progress()

    def fel_failed(self, detail):
        (self.cache / "connection-ui.log").write_text(detail, encoding="utf-8")
        summary = ("If the Mini cable is connected, unplug it before selecting Reconnect. "
                   "Leave the Mini switch ON. Keep the stick in its current port until Setup shows the connection steps.")
        if self.transfer_started:
            summary = ("If the Mini’s screen still shows progress, leave the cable and stick connected. "
                       "When the screen stops showing progress, follow its instructions before reconnecting. "
                       + summary)
        self.transfer_started = False
        self.error("Connection interrupted", summary, self.arm, "Reconnect")

    def installing(self):
        if self.action == "owner-backup":
            self.show(3, "Copying the factory backup",
                      "Keep the Mini cable connected to this PC and the stick in 2P. "
                      "When the Mini says BACKUP DONE - UNPLUG, unplug its cable to turn it off. "
                      "Then move the stick from 2P back to this PC.", locked=True)
            self.progress()
            self.watch_receipt(self.serial)
            return
        restoring = self.action.startswith("owner-restore")
        self.show(3, "Restoring factory settings" if restoring else "Installing on the Mini",
                  "The Mini’s screen shows the progress. When it says DONE - UNPLUG, unplug the Mini "
                  "and move the stick from the Mini’s 2P port back to this PC.", locked=True)
        self.progress()
        self.label("Setup will verify the receipt when the stick is back at this PC.",
                   style="Step.TLabel")
        self.watch_receipt(self.serial)

    def watch_receipt(self, serial):
        receipt_name = "owner-install.log" if self.action == "owner-install" else f"{self.action}.log"
        events = queue.Queue()
        def probe():
            try:
                volume = stick_root(find_stick(self.chosen))
                receipt = volume / "vf2/maint" / receipt_name
                lines = receipt.read_text().splitlines() if receipt.is_file() else []
                events.put((volume, lines[-1]) if lines and lines[-1].startswith("exit=") else None)
            except (OSError, ValueError, subprocess.SubprocessError):
                events.put(None)
        def poll():
            if serial != self.serial:
                return
            try:
                result = events.get_nowait()
            except queue.Empty:
                self.root.after(80, poll)
                return
            if result:
                self.receipt(*result)
            else:
                self.root.after(1500, lambda: self.watch_receipt(serial))
        threading.Thread(target=probe, daemon=True).start()
        self.root.after(80, poll)

    def receipt(self, volume, outcome):
        self.transfer_started = False
        if outcome != "exit=0":
            if outcome == "exit=12" and self.action == "owner-install":
                fingerprint = volume / "vf2/maint/firmware-fingerprint.txt"
                if fingerprint.is_file() and fingerprint.stat().st_size <= 1024:
                    rows = fingerprint.read_bytes().splitlines()
                    pattern = rb"nand[a-g] [1-9][0-9]* [0-9a-f]{64}"
                    if (len(rows) == 7 and all(re.fullmatch(pattern, row) for row in rows)
                            and [row[4] for row in rows] == list(b"abcdefg")):
                        report = Path(tempfile.mkdtemp(prefix="firmware-", dir=self.cache))
                        (report / fingerprint.name).write_bytes(b"\n".join(rows) + b"\n")
                        self.error("Unsupported factory firmware",
                                   "Setup stopped before writing NAND. Send us the firmware fingerprint "
                                   "to help identify this version. It contains only partition sizes and hashes.",
                                   lambda: self.open_folder(report), "Open firmware fingerprint")
                        return
            reason = ("The Mini’s boot partitions did not match a supported pair." if outcome == "exit=12"
                      else f"The Mini ended the job with code {outcome[5:]}.")
            self.error("The Mini stopped the job", reason + " Open the stick’s receipt folder.",
                       lambda: self.open_folder(volume / "vf2/maint"), "Open receipts")
            return
        if self.action == "owner-backup":
            self.import_factory_backup(volume)
            return
        if self.action.startswith("owner-restore"):
            journal = volume / "vf2/maint/owner-restore.journal"
            if self.action == "owner-restore" and (
                not journal.is_file() or journal.read_text().splitlines()[-1:] != ["factory-restored"]
            ):
                self.error("The restore receipt is incomplete", "Keep the stick at this PC and open the receipts.",
                           lambda: self.open_folder(volume / "vf2/maint"), "Open receipts")
                return
            try:
                mark_factory_restored(volume)
            except OSError as error:
                self.error("The restore marker could not be saved", str(error),
                           lambda: self.receipt(volume, outcome), "Retry")
                return
            self.restore_done()
            return
        if not installed_receipt(volume):
            self.error("The install receipt is incomplete", "Open the stick’s receipt folder and check its journal.",
                       lambda: self.open_folder(volume / "vf2/maint"), "Open receipts")
            return
        if self.used_preverified_backup:
            self.show(4, "Verifying installation", "Keep the stick at this PC and leave the Mini unplugged.",
                      locked=True)
            self.progress()

            def finish(_):
                if not installed_receipt(volume):
                    raise ValueError("The verified install receipt is missing.")
                clear_completed_reinstall(volume)

            self.work(finish, lambda _: self.done(), lambda error: self.error(
                "Setup could not finish the install receipt", error,
                lambda: self.receipt(volume, outcome), "Retry"))
            return
        try:
            clear_completed_reinstall(volume)
        except OSError as error:
            self.error("Setup could not finish the install receipt", str(error),
                       lambda: self.receipt(volume, outcome), "Retry")
            return
        if (volume / INSTALL / "journal").read_text().splitlines()[-1] == "already-installed":
            self.done("The Mini is already set up. Keep your original factory backup. " + PLAY_INSTRUCTIONS)
        else:
            self.save_backup(volume)

    def import_factory_backup(self, volume):
        archive = next_archive(self.directory)
        self.show(4, "Verifying your factory backup",
                  "Keep the stick at this PC and leave the Mini unplugged while Setup verifies all seven NAND images.",
                  locked=True)
        self.progress()

        def copy(_):
            checked_worker(["archive-maintenance-dump.py", volume / BACKUP_JOB / "backup", archive])

        def saved(_):
            self.factory_backup = archive
            self.archive = archive
            self.backup_stick = self.chosen
            self.action = "owner-install"
            self.prepare_owner_games()

        self.work(copy, saved, lambda error: self.error("Backup could not be verified", error,
                  lambda: self.import_factory_backup(volume), "Retry backup"))

    def add_menu_art(self, backup, finished):
        self.show(4, "Adding menu art",
                  "Keep the Setup stick connected while Setup generates the title and control panels.",
                  locked=True)
        self.progress()

        def generate(_):
            volume = stick_root(find_stick(self.chosen))
            install_menu_art(backup, volume / "vf2/stock/images")

        self.work(generate, lambda _: finished(), lambda error: self.error(
            "Menu art could not be added", error, lambda: self.add_menu_art(backup, finished), "Retry"))

    def save_backup(self, volume):
        path = next_archive(self.directory)
        self.show(4, "Saving your factory backup",
                  f"Keep the stick at this PC while Setup copies and verifies your factory backup.\n\nSaving beside Setup in: {path.name}", locked=True)
        progress = tk.IntVar()
        self.progress(progress)
        source = volume / INSTALL / "backup"
        expected = sum(p.stat().st_size for p in source.glob("nand?.img"))
        def copy(_):
            checked_worker(["archive-maintenance-dump.py", source, path])
        serial = self.serial
        def meter():
            if serial != self.serial:
                return
            try:
                done = sum(p.stat().st_size for p in path.glob("nand?.img"))
                progress.set(min(99, 100*done//max(1, expected)))
            except OSError:
                pass
            self.root.after(250, meter)
        self.root.after(250, meter)
        def saved(_):
            progress.set(100)
            self.archive = path
            self.add_menu_art(path, prepare_splash)

        def prepare_splash():
            assets = ROOT / "owner-assets"
            if not (assets / "bootstatus-owner").is_file():
                self.done()
                return
            self.show(4, "Preparing the owner boot screen",
                      "Setup is building the boot image from your verified backup.", locked=True)
            self.progress()

            def build(_):
                return build_owner_splash(path, self.inputs[0], assets,
                                          volume / INSTALL / "target/nandc.img", path / "owner-splash")

            self.work(build, lambda _: self.done(), lambda error: self.error(
                "The owner boot image could not be prepared", error, self.done, "Finish"))
        self.work(copy, saved, lambda error: self.error("Backup could not be verified",
                  error + "\nFree space in Setup’s folder or reconnect the stick, then retry.",
                  lambda: self.save_backup(volume), "Retry backup"))

    def done(self, summary=PLAY_INSTRUCTIONS, *, title="Setup complete"):
        self.transfer_started = False
        self.show(5, title, summary, self.root.destroy, next_text="Finish")
        if self.archive:
            self.label(f"Saved beside Setup in: {self.archive.name}")
            ttk.Button(self.body, text="Open folder", command=lambda: self.open_folder(self.archive)).pack(anchor="w", pady=8)

    def restore_done(self):
        self.action = "restore-choice"
        self.done("Leave the stick at this PC. With the Mini switch ON, plug the Mini’s cable "
                  "into this PC or a USB charger. The Mini starts the stock menu.",
                  title="Factory restore complete")

    def restore(self):
        self.action = "restore-choice"
        self.selected.set("")
        self.archive_choice.set("")
        self.show(0, "Restore factory", "Keep the stick at this PC while Setup checks for a verified factory backup.",
                  back=self.welcome)
        self.stick_list = ttk.Frame(self.body)
        self.stick_list.pack(fill="x")
        self.progress()

        def find(_):
            archives = []
            for path in sorted(self.directory.glob(BACKUP_PREFIX + "*")):
                if not path.is_dir():
                    continue
                try:
                    checked_worker(["archive-maintenance-dump.py", path, "--verify-only"])
                except ValueError:
                    continue
                archives.append(path)
            return archives
        self.work(find, self.restore_archives)

    def restore_archives(self, paths):
        self.show(0, "Restore factory", "Connect the installed USB stick to this PC and choose it and your verified factory backup.", back=self.welcome)
        if not paths:
            self.label(f"Put your verified factory backup folder here: {self.directory}", style="Bad.TLabel")
            ttk.Button(self.body, text="Check again", command=self.restore).pack(anchor="w")
            return
        self.label("Backup", (6, 4), "Step.TLabel")
        for path in paths:
            ttk.Radiobutton(self.body, text=path.name, value=str(path), variable=self.archive_choice).pack(anchor="w")
        if len(paths) == 1:
            self.archive_choice.set(str(paths[0]))
        self.label("USB stick", (12, 4), "Step.TLabel")
        self.stick_list = ttk.Frame(self.body)
        self.stick_list.pack(fill="x")
        self.refresh_sticks(self.serial)

    def confirm_restore(self):
        if not self.archive_choice.get() or not self.inputs or not self.inputs[0]:
            self.error("Restore inputs are missing", "Put the kit beside Setup and choose a verified backup.", self.welcome)
            return
        stick = self.selected_stick()
        volume = stick_root(stick)
        if restored_receipt(volume):
            self.restore_done()
            return
        if not installed_receipt(volume):
            self.error("The stick is missing an install receipt", "Connect the original installed stick.", self.restore)
            return
        receipts = volume / "vf2/maint"
        legacy = receipts / "owner-restore-C.log"
        journal = receipts / "owner-restore.journal"
        legacy_done = legacy.is_file() and legacy.read_text().splitlines()[-1:] == ["exit=0"]
        journal_end = journal.read_text().splitlines()[-1:] if journal.is_file() else []
        recovering = (legacy_done and not journal.is_file()) or journal_end in (
            ["nandc-verified"], ["write-intent-nandb"]
        )
        if not recovering and (legacy.is_file() or journal.is_file()):
            self.error("The earlier restore needs review", "Keep the stick at this PC and open the receipts "
                       "before trying FEL recovery.",
                       lambda: self.open_folder(receipts), "Open receipts")
            return
        action = "owner-restore-B" if recovering else "owner-restore"
        prompt = ("Finish the interrupted factory restore with the verified backup?"
                  if recovering else "Restore the Mini’s original factory software in one connection?")
        if not messagebox.askyesno("Confirm factory restore", prompt, default="no"):
            return
        self.chosen = stick["Identity"]
        archive = Path(self.archive_choice.get())
        self.show(1, "Checking the factory backup", "Keep the stick connected.", locked=True)
        self.progress()

        def arm(_):
            _, _, manifest = self.make_inputs()
            checked_worker(["archive-maintenance-dump.py", archive, "--verify-only"])
            current = stick_root(find_stick(self.chosen))
            marker = (archive / "pc-verified").read_bytes()
            raw = (current / INSTALL / "backup/SHA256SUMS").read_bytes()
            if marker.strip() != hashlib.sha256(raw).hexdigest().encode("ascii"):
                raise ValueError("The PC archive does not match the installed stick’s factory backup.")
            (current / "vf2/maint/pc-verified").write_bytes(marker)
            set_job(current, action)
            return manifest

        def ready(manifest):
            self.action = action
            self.archive = archive
            self.manifest = manifest
            self.arm()
        self.work(arm, ready)

    def cancel(self):
        if self.transfer_started or self.page in (3, 4) or (self.busy and self.page == 1):
            return
        process = self.process
        if process and process.poll() is None:
            if not messagebox.askyesno("Cancel setup?", "Stop listening for the Mini?", default="no"):
                return
            subprocess.run(["taskkill.exe", "/PID", str(process.pid), "/T", "/F"],
                           capture_output=True)
        self.root.destroy()


def main(manifest=None, receipt_dir=None):
    root = aware_window()
    wizard = Setup(root)
    if manifest is None:
        wizard.welcome()
    else:
        wizard.manifest = manifest
        wizard.cache = receipt_dir
        wizard.connect_only = True
        wizard.arm()
    root.mainloop()


if __name__ == "__main__":
    if sys.argv[1:2] == ["--worker"]:
        worker_entry()
    elif sys.argv[1:2] == ["--derive-inputs"] and len(sys.argv) == 4:
        materialize(Path(sys.argv[2]), ROOT / "owner-assets", Path(sys.argv[3]))
    elif sys.argv[1:2] == ["--derive-owner-boot"] and len(sys.argv) == 5:
        prepare_boot(Path(sys.argv[2]), Path(sys.argv[3]), Path(sys.argv[4]))
    elif sys.argv[1:2] == ["--derive-owner-splash"] and len(sys.argv) == 6:
        build_owner_splash(Path(sys.argv[2]), Path(sys.argv[3]), ROOT / "owner-assets",
                           Path(sys.argv[4]), Path(sys.argv[5]))
    elif sys.argv[1:2] == ["--connect-only"] and len(sys.argv) == 4:
        main(Path(sys.argv[2]).resolve(strict=True), Path(sys.argv[3]).resolve(strict=True))
    elif sys.argv[1:2] == ["--offline-demo"] and len(sys.argv) == 4:
        from wizard_demo import run
        run(Setup, backend, Path(sys.argv[2]).resolve(), Path(sys.argv[3]).resolve(), aware_window)
    else:
        main()
