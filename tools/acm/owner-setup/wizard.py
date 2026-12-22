"""Small Windows-capable wizard for building an offline stick image."""
import queue
import threading
import tkinter as tk
from pathlib import Path
from tkinter import filedialog, messagebox, ttk

from setup_image import prepare_image


def main():
    root = tk.Tk()
    root.title("Astro City Mini Setup Preview")
    form = ttk.Frame(root, padding=16)
    form.grid(sticky="nsew")
    form.columnconfigure(1, weight=1)
    root.columnconfigure(0, weight=1)
    fields = {}
    for row, (label, choose) in enumerate((
        ("Release payload", filedialog.askdirectory),
        ("ACM-CFW kit folder", filedialog.askdirectory),
        ("VF2 ROM ZIP", filedialog.askopenfilename),
        ("Daytona ROM ZIP", filedialog.askopenfilename),
        ("New stick image", lambda: filedialog.asksaveasfilename(defaultextension=".img")),
    )):
        value = tk.StringVar()
        fields[label] = value
        ttk.Label(form, text=label).grid(row=row, column=0, sticky="w", pady=4)
        ttk.Entry(form, textvariable=value, width=56).grid(row=row, column=1, sticky="ew", padx=8)
        ttk.Button(form, text="Browse", command=lambda dialog=choose, field=value:
                   field.set(dialog() or field.get())).grid(row=row, column=2)

    status = tk.StringVar(value="Builds a file. Physical drives and the Mini are outside this preview.")
    ttk.Label(form, textvariable=status, wraplength=520).grid(row=6, column=0, columnspan=3, sticky="w", pady=12)

    def create():
        paths = [value.get().strip() for value in fields.values()]
        if not all(paths):
            messagebox.showerror("Missing input", "Select a file or folder for each field.")
            return
        payload, kit, vf2, daytona, output = map(Path, paths)
        if not messagebox.askokcancel("Build image", f"Create a new 2 GiB image at {output}?"):
            return
        button.state(["disabled"])
        status.set("Checking inputs and building the image…")
        result = queue.Queue()

        def work():
            try:
                prepare_image(payload, [vf2], [daytona], kit, output)
            except Exception as error:
                result.put(str(error))
            else:
                result.put(None)

        def poll():
            try:
                error = result.get_nowait()
            except queue.Empty:
                root.after(100, poll)
                return
            button.state(["!disabled"])
            status.set(error if error else f"Verified image: {output}")

        threading.Thread(target=work, daemon=True).start()
        root.after(100, poll)

    button = ttk.Button(form, text="Build image", command=create)
    button.grid(row=7, column=2, sticky="e")
    root.mainloop()


if __name__ == "__main__":
    main()
