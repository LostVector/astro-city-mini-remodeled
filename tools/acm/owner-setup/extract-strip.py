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
    args = parser.parse_args()

    font_data = checked_bytes(args.font, "29160a80ff49ddcab2c97711247e08b1fab27a484a329ce8b813d820dc559031")
    font = ImageFont.truetype(BytesIO(font_data), 28, layout_engine=ImageFont.Layout.BASIC)

    labels = [
        ('startup','Loading\u2026'), ('wait','Checking for USB\u2026'),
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
        ImageDraw.Draw(fg).text((400,404),label,font=font,anchor='mm',fill=255)
        ImageDraw.Draw(shadow).text((400,406),label,font=font,anchor='mm',fill=225,stroke_width=1)
        mask(name+'_fg', fg)
        mask(name+'_shadow', shadow.filter(ImageFilter.GaussianBlur(3)))

    shadow = Image.new('L',(800, 480))
    ImageDraw.Draw(shadow).rounded_rectangle((339,437,461,442),radius=2,fill=185)
    mask('bar_shadow', shadow.filter(ImageFilter.GaussianBlur(2)))
    data = ("\n".join(lines) + "\n").encode("ascii")
    expected = "b75a9c4d917faeb9bb80e9cfc710ef45d32f51c4bf560e4b0eb87823cac6f80d"
    actual = hashlib.sha256(data).hexdigest()
    if actual != expected:
        raise SystemExit(f"Generated header: expected SHA-256 {expected}, got {actual}")
    args.output.write_bytes(data)
    print(f"{actual}  {args.output}")


if __name__ == "__main__":
    main()
