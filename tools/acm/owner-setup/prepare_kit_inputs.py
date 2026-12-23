"""Validate the pinned files and exact RAM-only argv list."""
import hashlib
from pathlib import Path


def EXPECTED(manifest):
    expected = (
        ("sunxi-fel.exe", "626a16c6fa8ff9638a52222452d7bed7f5922537f530494be4ba0845bca23203"),
        ("fes1.bin", "c52453e318ba23dd0160059f1b7c9d2af5bbc1d5f5c2385d3bca3f3f73cbfdd8"),
        ("kit-persistent.uImage", "13286c3651b26ea2baad885ad7e6f56d748f117e8bb4aeee35556256c3f3dc60"),
        ("kit-halt-uramdisk", "d70bc34a1eef8d45c06db581c5d7328f584c5457ab030d04575679bb77e2d08d"),
        ("u-boot-acm-lcd.bin", "425f5f15dee05516e30e10eeddb19e43f81387186ac830633d1da2518dfc1e96"),
    )
    inputs = manifest["sha256"]
    paths = {}
    for name, digest in expected:
        matched = [Path(p) for p, h in inputs.items() if Path(p).name == name and h == digest]
        if len(matched) != 1:
            raise ValueError(f"unexpected manifest entry for {name}")
        paths[matched[0]] = digest
    fel, fes, kernel, initrd, loader = map(str, paths)
    commands = [[fel, "-v", "-p"] + argv for argv in (
        ["write", "0x2000", fes], ["exe", "0x2000"],
        ["write", "0x43800000", kernel], ["write", "0x48000000", initrd],
        ["write", "0x47000000", loader], ["exe", "0x47000000"],
    )]
    if len(inputs) != len(expected) or commands != manifest["fel_argv"]:
        raise ValueError("FEL manifest differs from the approved SRAM/DRAM sequence")
    paths[Path(fel).with_name("sunxi-fel-handshake.exe")] = "7e27ca1513321ec332505c860dad81efdf52806a992d8ee5d019e1c4242ab1d6"
    for path, digest in paths.items():
        if not path.is_absolute() or hashlib.sha256(path.read_bytes()).hexdigest() != digest:
            raise ValueError(f"file verification failed: {path}")
    return paths, commands
