# Helper and large-stick qualification, 2026-12-28

## Source-built helpers

The Debian ARM helper recipe produced compose-icon `fde42d5e` and
clock-watch `8d0aad85`. ARM QEMU compared the old and new icon helpers
on the two installed menu titles in all four languages using the
owner's archived title and badge inputs. All eight composed PNG files
matched byte for byte.

Clock-watch matched the output and exit status after removing the
monotonic timestamp. The fixtures covered measured restored clocks
from the A2 Daytona run, an uncapped restore, cooling states with a valid
and excessive cap, and invalid telemetry. These are checks of the
`verify` mode with private sysfs files, not live clock or thermal tests.

The squashfs evlog built from `38daf8a` matches the previous binary
`a54adab2` byte for byte. In an isolated test root it produced the same
normal and `-p` logs on the R325b panel input stream plus explicit
power press/release events. Both images retain the historical behavior
of logging all events in that squashfs utility. The separate runtime
logger retains its power-only option.

Two squashfs packs matched `3b34b544`. The unpacked trees differ only
in the compose-icon bytes. File names, modes, ownership, timestamps
and the game executable symlink match. Windows reconstructed the same
image with the BusyBox supplied by the owner's verified NANDD backup.
The Setup stick read back all 31 exact pins after the three-file update.
The previous files are archived on the PC.

## Windows large-stick preparation

The stock Windows 11 storage formatter ran on attached dynamic VHDX
images with virtual capacities of 64 GiB and 128 GiB. The fixture copy
of Setup replaced only the removable-device eligibility check with an
allowlist for the exact image being tested. The real Windows
initialization, partition creation, FAT32 formatter and readback
checks ran. The test did not operate on a physical disk.

| VHDX | Partition table | Offset | First partition | Cluster size | Setup format time |
| --- | --- | --- | --- | --- | --- |
| 64 GiB | MBR, type 0x0c | 1 MiB | 8 GiB FAT32 | 4096 bytes | 7.260 s |
| 128 GiB | MBR, type 0x0c | 1 MiB | 8 GiB FAT32 | 4096 bytes | 7.251 s |

The harness detached and deleted both images.

QEMU 7.2 on `orangepi-pc` attached a sparse, read-only 128 GiB virtual USB
mass-storage disk holding the 8 GiB FAT32 partition. The production
cabinet kernel stalled before init, including with the Orange Pi
device tree. It has no QEMU A33 board target in this configuration.

With the Debian ARM 6.1.176 test kernel and its USB/FAT/SquashFS modules,
the guest enumerated `sda` as 268,435,456 512-byte sectors. The unchanged
production init mounted `sda1`, reported `USB root device found... mounting`,
and handed off to the actual updated squashfs init. Its fallback mounted
the squashfs directly after the older overlayfs driver name was rejected.
The squashfs init then reached its stock NAND and display setup, which
the virtual board cannot supply. The test verifies USB mount and stick
handoff under a test kernel. The production-kernel boot on the virtual
board remains unverified.

## Final package scan

The frozen Setup and USB candidate contained 8,150 files. The separate
expanded squashfs contained 18 file paths, including the BusyBox
symlink. Both were scanned against 79 local reference members. There
were zero 16-word TGP matches in both scans and no matches in
`atlas-bank.txt` or `daytona.env`. The already-built game binaries
and the owner-built squashfs are outside the distributable tree.

The Setup tree had 390,176 raw 64-byte match rows and 1,299 uniform-byte
summary rows. The expanded squashfs had 2,438 raw match rows and 66
uniform-byte summary rows. These include coincident byte patterns in
open runtime binaries, link inputs and padding. The full per-file,
per-offset match reports are archived locally as
`final-package-raw-hits.tsv.gz` and
`final-expanded-boot-raw-hits.tsv.gz`. The raw count is not a count of
distinct embedded game assets.
