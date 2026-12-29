"""Validate the pinned files and exact RAM-only argv list."""
import hashlib
from pathlib import Path


RAMDISKS = {
    "kit-owner-center-uramdisk": "53eb8999947150620e467c0e0466ac2b2fd0dc524704801bfd564e563dc43ab5",
    "kit-owner-restore-uramdisk": "11c0164f88b249eb50c91682cb3b7f86033e6ad813ea679b862f60139c9f3487",
    "kit-halt-display-uramdisk": "8fe094daa0f013d8d9f38277e3397f1210250f3363e792740ac7f7244b7a8081",
    "kit-maintenance-uramdisk": "1b74179ae8068298529407853d4ac1916ecde8a1fe4935238a727dffe42fff41",
    "kit-owner-setup-uramdisk": "8ad42026d3bb52f52643700cd1bb6114dfa9b14c57b3fd72dded124556d420e1",
}


def EXPECTED(manifest):
    inputs = manifest["sha256"]
    ramdisks = [Path(path).name for path in inputs if Path(path).name in RAMDISKS]
    if len(ramdisks) != 1:
        raise ValueError("expected exactly one pinned kit ramdisk")
    ramdisk = ramdisks[0]
    expected = (
        ("sunxi-fel.exe", "626a16c6fa8ff9638a52222452d7bed7f5922537f530494be4ba0845bca23203"),
        ("fes1.bin", "c52453e318ba23dd0160059f1b7c9d2af5bbc1d5f5c2385d3bca3f3f73cbfdd8"),
        ("kit-persistent.uImage", "13286c3651b26ea2baad885ad7e6f56d748f117e8bb4aeee35556256c3f3dc60"),
        (ramdisk, RAMDISKS[ramdisk]),
        ("u-boot-kit-nandargs.bin", "5f2124b3ad1daf2f3335c4c6c76731a8f1baf236db5d988cf87f84dbae19256f"),
    )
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
