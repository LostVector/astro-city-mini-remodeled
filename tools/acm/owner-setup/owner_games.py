"""Build and verify the pinned game frontends before Setup writes a stick."""
from hashlib import sha256
import json
import os
from pathlib import Path
import shutil
import subprocess
import tempfile

GAME_SHA = {
    "vf2": "8ae35a3ca6e5eb0af3ba1b96b6f0d57555151593aae06cce3b68ade449029bc6",
    "daytona": "78e287336ba033561c43d16148130681b686c8cf7bba245eba1176955a8663f5",
}
MICROCODE_SHA = {
    "vf2": "6c3858903f6f0f701f76cfe43ef542ab5b1aea759875cbe79ae4b6c8765c813d",
    "daytona": "f819e4bf81eaf21b6ba6b44f40ff3415fd04bc7c9057bb91c77d3a196d7fd27c",
}
FIRMWARE_FILES = {
    "libMali.so": ("usr/lib/libMali.so", "c14e05fcdc50fa236b899e6a78e9d17fc83b3ce491ca1c207e99ab4115ccb102"),
    "libasound.so.2": ("usr/lib/libasound.so.2.0.0", "5137ffc68fd54ff4f40e7944b1cae115d26fe29c5b8e760b89fd6f361d4f637c"),
}


def digest(path):
    with path.open("rb") as stream:
        value = sha256()
        for chunk in iter(lambda: stream.read(1024 * 1024), b""):
            value.update(chunk)
        return value.hexdigest()


def verify(path, expected, description):
    if not path.is_file() or digest(path) != expected:
        raise ValueError(f"{description} does not match this release. Setup stopped before writing the stick.")


def firmware_inputs(folder, *, archive=None):
    from dissect.extfs import ExtFS

    candidates = ([archive / "nandd.img"] if archive is not None else
                  [folder / "nandd.img", *sorted(folder.glob("Astro City Mini backup */nandd.img"))])
    for backup in candidates:
        if not backup.is_file():
            continue
        try:
            with backup.open("rb") as stream:
                filesystem = ExtFS(stream)
                libraries = {name: filesystem.get(source).open().read()
                             for name, (source, _) in FIRMWARE_FILES.items()}
        except (OSError, ValueError):
            continue
        if all(sha256(data).hexdigest() == FIRMWARE_FILES[name][1] for name, data in libraries.items()):
            return libraries
    raise ValueError("Setup needs nandd.img from your Astro City Mini factory backup. "
                     "Put it beside Setup or keep it in its Astro City Mini backup folder.")


def run(executable, arguments, directory, *, env=None):
    result = subprocess.run([str(executable), *map(str, arguments)], cwd=directory,
                            capture_output=True, text=True, errors="replace", timeout=600, env=env,
                            creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
    if result.returncode:
        detail = (result.stderr or result.stdout).strip()
        raise ValueError(f"{executable.name} exited with code {result.returncode}. {detail}")


def owner_build_inputs(folder):
    bundle = folder / "owner-build"
    if not (bundle / "manifest.json").is_file():
        raise ValueError("The owner build bundle is missing. Restore the owner-build folder beside Setup.")
    return bundle


def prepare_games(folder, roms, cache, generate, *, archive=None):
    bundle = owner_build_inputs(folder)
    manifest_path = bundle / "manifest.json"
    manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
    cache.mkdir(parents=True, exist_ok=True)
    results = {}
    firmware = None
    for title, expected in GAME_SHA.items():
        inputs_digest = sha256(f"{digest(roms[title])}:{digest(manifest_path)}".encode("ascii")).hexdigest()
        key = f"{title}-{inputs_digest}"
        saved = cache / key
        if saved.is_file() and digest(saved) == expected:
            results[title] = saved
            continue
        if firmware is None:
            firmware = firmware_inputs(folder, archive=archive) if archive is not None else firmware_inputs(folder)
        with tempfile.TemporaryDirectory(prefix=f"{title}-", dir=cache) as scratch:
            work = Path(scratch)
            game = bundle / title
            shutil.copytree(game / "src", work / "src")
            shutil.copyfile(roms[title], work / "rom.zip")
            run(game / "owner-tgp-bootstrap.exe", [], work)
            verify(work / "uploaded.bin", MICROCODE_SHA[title], f"{title.upper()} uploaded TGP program")
            gen = work / "build/gen"
            gen.mkdir(parents=True)
            generate(work / "uploaded.bin", gen / "vf2_tgp.inc")
            for name, data in firmware.items():
                (work / name).write_bytes(data)
            cc = bundle / "toolchain/bin/arm-linux-gnueabihf-g++.exe"
            strip = cc.with_name("arm-linux-gnueabihf-strip.exe")
            options = manifest[title]
            run(cc, [*options["compile"], "-c", "src/core/mb86233_aot.cpp", "-o", "owner-tgp.o"], work)
            link_args = [arg.replace("{inputs}", game.as_posix()) for arg in options["link"]]
            arm_libraries = bundle / "toolchain/arm-linux-gnueabihf/lib"
            env = os.environ.copy()
            env.pop("ACM_ARM_A8_ORDER", None)
            order = game / "arm-a8-order.txt"
            if order.is_file():
                shutil.copyfile(order, work / order.name)
                env["ACM_ARM_A8_ORDER"] = order.name
            run(cc, [*link_args, f"-Wl,-rpath-link,{arm_libraries.as_posix()}", "-o", "game.elf"],
                work, env=env)
            run(strip, ["-o", "game", "game.elf"], work)
            output = work / "game"
            verify(output, expected, f"Built {title.upper()} frontend")
            output.replace(saved)
        results[title] = saved
    return results


def stage_games(games, runtime):
    for title, expected in GAME_SHA.items():
        source = games[title]
        verify(source, expected, f"Cached {title.upper()} frontend")
        destination = runtime / f"{title}-acm"
        shutil.copyfile(source, destination)
        verify(destination, expected, f"Staged {title.upper()} frontend")
