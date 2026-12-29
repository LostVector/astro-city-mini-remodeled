"""Capture ROM-free inputs from the two recorded release link commands."""
import argparse
import json
from pathlib import Path
import shlex
import shutil

CORE_FILES = (
    "mb86233_aot.cpp", "mb86233.cpp", "mb86233.h", "mame_shim.h", "tgp_sample_context.h",
)
STOCK = {"libMali.so", "libasound.so.2"}


def capture(title, output, tree, log):
    unit = "mb86233_aot.o" if title == "vf2" else "mb86233_daytona_aot.o"
    commands = log.read_text(encoding="utf-8").splitlines()
    link = shlex.split([row for row in commands if f"/{unit}" in row and " -Wl,-Map," in row][-1])
    compile_entry = next((row for row in commands if f"/{unit}" in row and " -c " in row), None)
    flags = link[1:next(i for i, arg in enumerate(link) if arg.endswith(".o"))]
    if compile_entry:
        compile_args = shlex.split(compile_entry)
        flags = compile_args[1:compile_args.index("-c")]
    compile_flags = [arg for arg in flags if not arg.startswith("-I") and arg not in ("-MMD", "-MP")]
    compile_flags += ["-Ibuild/gen"]
    if title == "daytona":
        compile_flags += ["-DMODEL2_ORIGINAL", "-ffp-contract=off"]
    game = output / title
    core = game / "src/core"
    core.mkdir(parents=True)
    for name in CORE_FILES:
        source = tree / "src/core" / name
        if source.exists():
            shutil.copyfile(source, core / name)
    objects = game / "objects"
    objects.mkdir()
    link_args = []
    skip_output = False
    for index, arg in enumerate(link[1:], 1):
        if skip_output:
            skip_output = False
            continue
        if arg == "-o":
            skip_output = True
        elif arg.startswith(("-Wl,-Map,", "-I")):
            continue
        elif Path(arg).name == unit:
            link_args.append("owner-tgp.o")
        elif Path(arg).name in STOCK:
            link_args.append(f"./{Path(arg).name}")
        elif arg.endswith((".a", ".o")):
            source = tree / arg
            name = f"{index:03d}-{source.name}"
            shutil.copyfile(source, objects / name)
            link_args.append(f"{{inputs}}/objects/{name}")
        else:
            link_args.append(arg)
    if title == "vf2":
        order = Path(__file__).with_name("vf2-arm-a8-order.txt")
        shutil.copyfile(order, game / "arm-a8-order.txt")
        # Keep the pinned note when Windows paths change the input debug data.
        link_args.append("-Wl,--build-id=0xf0781a8cbd53ca6ecc0b5a35d2880b2979922cd9")
    return {"compile": compile_flags, "link": link_args}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("output", type=Path)
    parser.add_argument("--vf2", nargs=2, metavar=("TREE", "LOG"), type=Path, required=True)
    parser.add_argument("--daytona", nargs=2, metavar=("TREE", "LOG"), type=Path, required=True)
    args = parser.parse_args()
    args.output.mkdir()
    manifest = {title: capture(title, args.output, *getattr(args, title)) for title in ("vf2", "daytona")}
    (args.output / "manifest.json").write_text(json.dumps(manifest, indent=2) + "\n", encoding="utf-8")


if __name__ == "__main__":
    main()
