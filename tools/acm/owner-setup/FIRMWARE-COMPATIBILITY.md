# Factory firmware compatibility

Setup currently recognizes one original Astro City Mini factory B/C pair.
The exact B and C pins are listed in [the accepted release](../ACCEPTED-RELEASE.md).
The supported installed pairs are separate from that factory pair.

| Component | Inputs and firmware dependency |
| --- | --- |
| NAND B | The first 128 KiB comes from the pinned kit's environment. The remaining 1,966,080 bytes come from the Mini's own B. Setup verifies the whole candidate. The prefix configures the fixed partition names, kernel load addresses, and USB and stock boot commands. A same-sized B with a different tail will produce a different image. |
| NAND C | The first-install image uses the kit's FAT12 layout, pinned #31 kernel, and built ramdisk. The centered owner recipe replaces exactly the kernel painter range with the owner's verified raster, keeping the kernel trailer format and decompressed layout. Both routes use the kit kernel and compatible factory boot handoff. |
| SRAM and RAM | FES1, patched memboot, the kernel, and the maintenance ramdisk use fixed identities and load addresses. They are derived from the pinned kit and project source. They are loaded to volatile memory. |
| NAND A and D through G | Setup reads these partitions for the seven-partition backup. It leaves them in place. Factory boot and the enhanced overlay still depend on the original early assets, NANDD rootfs, display and audio drivers, and compatible stock paths. Mutable saved data is not factory identity evidence. |

Keep exact B/C pair checks. Equal sizes, a recognized kernel family and a
valid FAT BPB establish some structural properties. They leave unknown
the boot environment tail, firmware handoff, display/audio ABI, and the
behavior of the mixed pairs during installation or recovery. A future
variant needs an independently verified backup manifest, compatible
read-only boot tests for mixed pairs, and a demonstrated recovery path
before adding full hashes to the allowlist.

For an unknown pair, install ends before any NAND write and reports
`firmware-fingerprint.txt`. This file lists the seven partition names,
byte counts, and SHA-256 hashes. On return to the PC, use **Open firmware
fingerprint** and share only that file plus the advertised firmware
version if known. Keep your NAND images and ROM archives on your PC.
