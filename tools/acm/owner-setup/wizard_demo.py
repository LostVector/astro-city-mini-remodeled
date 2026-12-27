"""Frozen wizard walkthrough using a mock stick and the reviewed FEL mock."""
import base64
from pathlib import Path
import subprocess
import tkinter as tk


def capture(hwnd, path):
    destination = str(path.resolve()).replace("'", "''")
    snippet = f"""
Add-Type -AssemblyName System.Drawing
Add-Type @'
using System;
using System.Runtime.InteropServices;
public static class Capture {{
  [DllImport("user32.dll")] public static extern bool GetWindowRect(IntPtr w, out Rect r);
  public struct Rect {{ public int left, top, right, bottom; }}
}}
'@
$w=[IntPtr]{hwnd}
$r=New-Object Capture+Rect
if (![Capture]::GetWindowRect($w,[ref]$r)) {{ exit 1 }}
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


def run(setup, backend, manifest, output):
    import time

    output.mkdir()
    root = tk.Tk()
    root.geometry("760x575+80+80")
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

    def shot(name):
        root.update()
        time.sleep(.12)
        hwnd = int(root.wm_frame(), 16)
        capture(hwnd, output / f"{name}.png")

    demo.preflight_result(({key: (True, detail) for key, detail in (
        ("ACM-CFW kit", "Owner kit ZIP"), ("VF2 ROM ZIP", "Validated archive"),
        ("Daytona ROM ZIP", "Validated archive"), ("Release payload", "usb-release"),
        ("Backup space", "The backup will be saved beside Setup."),
    )}, None))
    shot("01-preflight")
    demo.usb()
    assert demo.selected_stick() == mock_stick
    shot("02-usb-stick")
    demo.show(1, "Preparing your stick",
              "Keep the stick connected while Setup writes and verifies the release.", locked=True)
    demo.progress(tk.IntVar(value=40))
    shot("03-preparing")
    result = subprocess.run(backend(["run-kit-arm.py", manifest, output / "mock-fel.txt", "--mock"]),
                            capture_output=True, text=True, check=True)
    assert "LISTENING (mock)" in result.stdout and "PASS six mock RAM-transfer commands" in result.stdout
    demo.fel_event("listening")
    shot("04-connect")
    demo.installing()
    shot("05-installing")
    demo.archive = demo.directory / "Astro City Mini backup 2026-12-27"
    demo.show(4, "Saving your factory backup",
              f"Setup is copying and verifying all seven NAND images.\n\n{demo.archive}", locked=True)
    demo.progress(tk.IntVar(value=56))
    shot("06-backup")
    demo.done()
    shot("07-done")
    demo.action = "restore-choice"
    demo.restore_archives([demo.archive])
    shot("08-restore")
    demo.page = 2
    demo.fel_failed("Mock connection timed out.")
    shot("09-connection-error")
    root.destroy()
