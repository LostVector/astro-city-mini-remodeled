"""Generate menu art from committed text and the owner's verified NANDD."""
from hashlib import sha256
from io import BytesIO
from pathlib import Path
import json
import os
import runpy
from tempfile import TemporaryDirectory

from PIL import Image, ImageDraw, ImageFont

from owner_splash import verify_backup
from setup_image import ROOT


FONT = ("usr/astro/datas/SourceHanSansJP-Bold.otf",
        "1c17c93069cf248b0af73f972c0a88dcc3d764f0af4e20cae153cf512e70c9b6")
PANEL = ("usr/astro/images/lang/1/control_panel_046.png",
         "2349d311cfd279d6d4b92cab753389bcc492fba924179a89bfd3689f6cbc7d9c")
SC_SHA = "94b38021a5901475a1d600f8a923a078ec6536315e27d995c71e997efac3e0ce"
TITLES = ("VIRTUA FIGHTER 2", "DAYTONA USA")
INTRO = (
    ("Step into the ring.", "Read your rival, guard the",
     "opening blow, and answer with", "a throw or a decisive strike."),
    ("The green flag is up.", "Pick a circuit, chase the pack,",
     "and carry your speed through", "the last turn."),
)


def bundled_sources():
    frozen = ROOT / "menu-art"
    if frozen.is_dir():
        return frozen / "make-art.py", frozen / "NotoSansSC-Bold.ttf"
    return (ROOT.parent / "usb-boot/stock/make-art.py",
            ROOT.parents[2] / "assets/fonts/NotoSansSC-Bold.ttf")


def read_asset(filesystem, pin):
    path, expected = pin
    content = filesystem.get(path).open().read()
    if sha256(content).hexdigest() != expected:
        raise ValueError(f"The owner backup has an unsupported menu asset: {path}.")
    return content


def overview(lines, font, racing):
    canvas = Image.new("RGBA", (499, 272))
    draw = ImageDraw.Draw(canvas)
    face = ImageFont.truetype(str(font), 26)
    for index, line in enumerate(lines):
        y = 83 if index == 0 else 140 + 28 * (index - 1)
        draw.text((48, y), line, font=face, fill="#f9f9f9", anchor="lt")
    footer = "COIN + START: pause menu  \u00b7  COIN+C/Z: volume"
    if racing:
        footer += "  \u00b7  START: view"
    draw.text((48, 239), footer, font=ImageFont.truetype(str(font), 14),
              fill="#f9f9f9", anchor="lt")
    return canvas


def controls(reference, font, racing):
    canvas = Image.new("RGBA", (647, 272))
    canvas.alpha_composite(reference.crop((41, 13, 191, 248)), (41, 13))
    columns = (225, 353, 481)
    tops = (53, 37, 37)
    names = ("Accelerate", "Brake", "Shift up", "Accelerate", "Brake", "Shift down") if racing else (
        "Guard", "Punch", "Kick", "Guard", "Punch", "Kick")
    draw = ImageDraw.Draw(canvas)
    label_font = ImageFont.truetype(str(font), 21)
    button_font = ImageFont.truetype(str(font), 24)
    for index, label in enumerate(names):
        row, column = divmod(index, 3)
        x, y = columns[column], tops[column] + row * 120
        cap = reference.crop((x, y, x + 105, y + 88))
        if row:
            for py in range(20, 53):
                left, right = cap.getpixel((34, py)), cap.getpixel((67, py))
                for px in range(37, 65):
                    mix = (px - 34) / 33
                    cap.putpixel((px, py), tuple(round(a + (b - a) * mix) for a, b in zip(left, right)))
            ImageDraw.Draw(cap).text((51, 34), "XYZ"[column], font=button_font, fill="#f5fff1",
                                     anchor="mm", stroke_width=1, stroke_fill="#090909")
        canvas.alpha_composite(cap, (x, y))
        draw.text((x + 52, y - 5), label, font=label_font, fill="#f9f9f9", anchor="mb")
    return canvas


def render_menu_art(backup, output, *, placeholders=True):
    from dissect.extfs import ExtFS

    verify_backup(backup)
    renderer, fallback = bundled_sources()
    if sha256(fallback.read_bytes()).hexdigest() != SC_SHA:
        raise ValueError("The bundled Simplified Chinese font failed verification.")
    render = runpy.run_path(str(renderer))
    with TemporaryDirectory(prefix="acm-menu-font-") as scratch:
        font = Path(scratch) / "SourceHanSansJP-Bold.otf"
        with (backup / "nandd.img").open("rb") as source:
            filesystem = ExtFS(source)
            font.write_bytes(read_asset(filesystem, FONT))
            with Image.open(BytesIO(read_asset(filesystem, PANEL))) as image:
                panel = image.convert("RGBA")
        for index, title in enumerate(TITLES):
            number = 50 + index
            control = controls(panel, font, bool(index))
            intro = overview(INTRO[index], font, bool(index))
            banner = render["title_row_image"]((528, 44), font, title)
            genres = render["RACING" if index else "FIGHTING"]
            for language, genre in enumerate(genres):
                directory = output / "lang" / str(language)
                directory.mkdir(parents=True, exist_ok=True)
                banner.save(directory / f"title_{number}.png")
                intro.save(directory / f"game_overview_{number:03}.png")
                control.save(directory / f"control_panel_{number:03}.png")
                detail = render["detail_block"](
                    (558, 196), font, language,
                    ("\u00a9SEGA", "1994", "MODEL2" if index else "MODEL2A", genre),
                    fallback,
                )
                detail.save(directory / f"game_details_low_{number:03}.png")
            if placeholders:
                render["title_card_image"]((362, 282), font, title).save(output / f"new_game_{number:03}.png")
                card = render["title_card_image"]((414, 306), font, title)
                for view in range(1, 4):
                    card.save(output / f"game_details_hi_{number:03}_{view}.png")


def install_menu_art(backup, folder):
    """Replace recognized text/control placeholders and preserve owner art."""
    manifest = json.loads((ROOT / "menu-art-placeholders.json").read_text(encoding="utf-8"))
    journal = folder.parent.parent / "menu-art"
    journal.mkdir(parents=True, exist_ok=True)
    with TemporaryDirectory(prefix="acm-menu-art-") as scratch:
        stage = Path(scratch)
        render_menu_art(backup, stage)
        for source in sorted(stage.rglob("*.png")):
            relative = source.relative_to(stage)
            target = folder / relative
            digest = sha256(source.read_bytes()).hexdigest()
            before = sha256(target.read_bytes()).hexdigest() if target.is_file() else None
            if before == digest or (before is not None and before not in manifest.get(relative.as_posix(), [])):
                continue
            target.parent.mkdir(parents=True, exist_ok=True)
            pending = journal / (relative.as_posix().replace("/", "-") + ".art-new")
            pending.unlink(missing_ok=True)
            with pending.open("xb") as stream:
                stream.write(source.read_bytes())
                stream.flush()
                os.fsync(stream.fileno())
            try:
                if target.exists():
                    if sha256(target.read_bytes()).hexdigest() != before:
                        continue
                    pending.replace(target)
                else:
                    pending.rename(target)
                if sha256(target.read_bytes()).hexdigest() != digest:
                    raise ValueError(f"Could not verify the generated menu image: {relative}")
            finally:
                pending.unlink(missing_ok=True)

        for index, game in enumerate(("VF2", "DAYTONA"), start=50):
            name = f"{index:03}"
            cards = [f"new_game_{name}.png"]
            cards += [f"game_details_hi_{name}_{view}.png" for view in range(1, 4)]
            entries = []
            for card in cards:
                target = folder / card
                digest = sha256((stage / card).read_bytes()).hexdigest()
                if target.is_file() and sha256(target.read_bytes()).hexdigest() == digest:
                    entries.append(f"{digest}  {card}\n")
            if entries:
                manifest = journal / f"{game}.sha256"
                with TemporaryDirectory(dir=journal) as scratch_manifest:
                    pending = Path(scratch_manifest) / manifest.name
                    with pending.open("w", encoding="ascii", newline="\n") as stream:
                        stream.writelines(entries)
                        stream.flush()
                        os.fsync(stream.fileno())
                    pending.replace(manifest)
