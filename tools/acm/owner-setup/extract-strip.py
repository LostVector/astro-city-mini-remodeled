#!/usr/bin/env python3
"""Generate bootstatus text and progress masks from the bundled Inter font."""

import argparse
import hashlib
from io import BytesIO
from pathlib import Path

from PIL import Image, ImageDraw, ImageFilter, ImageFont


def checked_bytes(path, expected):
    data = path.read_bytes()
    actual = hashlib.sha256(data).hexdigest()
    if actual != expected:
        raise SystemExit(f"{path}: expected SHA-256 {expected}, got {actual}")
    return data


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("font", type=Path)
    parser.add_argument("output", type=Path)
    parser.add_argument("--maintenance", type=Path)
    parser.add_argument("--owner", action="store_true")
    args = parser.parse_args()

    font_data = checked_bytes(args.font, "29160a80ff49ddcab2c97711247e08b1fab27a484a329ce8b813d820dc559031")
    font = ImageFont.truetype(BytesIO(font_data), 19 if args.owner else 28, layout_engine=ImageFont.Layout.BASIC)

    labels = [
        ('startup','Starting up\u2026' if args.owner else 'Loading\u2026'), ('wait','Checking for USB\u2026'),
        ('disk','Waiting for USB drive\u2026'), ('usb','Starting from USB\u2026'),
        ('stock','Starting stock system\u2026'),
        ('stock_disk','USB not ready. Starting stock system\u2026'),
    ]
    # This generated header stays with the local build artifacts.
    bounds = (130, 380, 670, 450)
    x, y, right, bottom = bounds
    lines = [f'#define STRIP_X {x}', f'#define STRIP_Y {y}',
             f'#define STRIP_W {right-x}', f'#define STRIP_H {bottom-y}',
             'struct mask { unsigned short x, y, w, h; const unsigned char *data; };']

    def emit(name, data):
        lines.append(f'static const unsigned char {name}[] = {{')
        for i in range(0,len(data),24):
            lines.append('    ' + ','.join(str(b) for b in data[i:i+24]) + ',')
        lines.append('};')

    def mask(name, im):
        rect = im.getbbox()
        assert rect[0] >= x and rect[1] >= y and rect[2] <= right and rect[3] <= bottom, (name, rect)
        emit(name+'_data', im.crop(rect).tobytes())
        lines.append(f'static const struct mask {name} = '
                     f'{{{rect[0]}, {rect[1]}, {rect[2]-rect[0]}, {rect[3]-rect[1]}, {name}_data}};')

    for name, label in labels:
        fg = Image.new('L', (800, 480))
        shadow = Image.new('L', (800, 480))
        ImageDraw.Draw(fg).text((400,409 if args.owner else 404),label,font=font,anchor='mm',fill=255)
        ImageDraw.Draw(shadow).text((400,411 if args.owner else 406),label,font=font,anchor='mm',fill=225,stroke_width=1)
        mask(name+'_fg', fg)
        mask(name+'_shadow', shadow.filter(ImageFilter.GaussianBlur(3)))

    shadow = Image.new('L',(800, 480))
    ImageDraw.Draw(shadow).rounded_rectangle((339,437,461,442),radius=2,fill=185)
    mask('bar_shadow', shadow.filter(ImageFilter.GaussianBlur(2)))
    data = ("\n".join(lines) + "\n").encode("ascii")
    expected = "b75a9c4d917faeb9bb80e9cfc710ef45d32f51c4bf560e4b0eb87823cac6f80d"
    actual = hashlib.sha256(data).hexdigest()
    if args.owner:
        expected = "8a949790d5815cfe919ab0d6ba6a06b7bb4c25814eb3206d68014b531e4fb8ad"
    if actual != expected:
        raise SystemExit(f"Generated header: expected SHA-256 {expected}, got {actual}")
    args.output.write_bytes(data)
    print(f"{actual}  {args.output}")
    if args.maintenance:
        emit_maintenance(font, args.maintenance)


def emit_maintenance(font, path):
    words = {
        "disk": "Waiting for USB drive…",
        "dump": "Backing up NAND ",
        "verify": "Verifying backup",
        "write_c": "Writing NAND C",
        "verify_c": "Verifying NAND C",
        "write_b": "Writing NAND B",
        "verify_b": "Verifying NAND B",
        "backup_done": "Backup done - unplug",
        "done": "Done – unplug",
        "failed": "Failed – code ",
        "unplug": "Unplug",
        "estimate": "Don't unplug – about ",
        "minutes": " min",
        "slash": "/",
    }
    words.update({f"digit_{i}": str(i) for i in range(10)})
    words = {name: label.upper() for name, label in words.items()}
    lines = []
    for name, label in words.items():
        offsets = []
        anchor = (8, 36)
        for kind in ("fg", "shadow"):
            mask = Image.new("L", (640, 64))
            is_shadow = kind == "shadow"
            ImageDraw.Draw(mask).text(
                (anchor[0], anchor[1] + 2 * is_shadow), label, font=font,
                anchor="ls", fill=225 if is_shadow else 255, stroke_width=int(is_shadow))
            if is_shadow:
                mask = mask.filter(ImageFilter.GaussianBlur(3))
            x0, y0, x1, y1 = mask.getbbox()
            values = mask.crop((x0, y0, x1, y1)).tobytes()
            symbol = f"maint_{name}_{kind}"
            lines.append(f"static const unsigned char {symbol}[] = {{")
            for i in range(0, len(values), 24):
                lines.append("    " + ", ".join(map(str, values[i:i + 24])) + ",")
            lines.append("};")
            offsets.append(f"{{{x0-anchor[0]}, {y0-anchor[1]}, {x1-x0}, {y1-y0}, {symbol}}}")
        lines.append(f"static const struct maint_piece maint_{name} = "
                     f"{{{round(font.getlength(label))}, {', '.join(offsets)}}};")
    lines.append("static const struct maint_piece *const maint_digits[] = {")
    lines.append("    " + ", ".join(f"&maint_digit_{i}" for i in range(10)))
    lines.append("};")
    path.write_bytes(("\n".join(lines) + "\n").encode("ascii"))


if __name__ == "__main__":
    main()
