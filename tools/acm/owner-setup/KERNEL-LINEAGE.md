# Cabinet candidate kernel lineage

The first cabinet candidate uses the verified ACM-CFW 20221203 persistent #31 kernel. The PC extracts it from the owner's kit. The repository changes carry neither a kernel binary nor captured logo pixels.

| Image | SHA-256 | uImage bytes | Self-decompressor prefix | Compressed Image | Raw Image bytes | Raw IKCONFIG range |
| --- | --- | ---: | --- | --- | ---: | --- |
| Kit RAM #18 | 49d13a41bee0 (prefix) | 3,548,520 | 0x40–0x3e8b | gzip, 0x3e8b–0x362532 | 7,270,552 | 0x504444–0x5086fe |
| Kit persistent #31 | 13286c3651b26ea2baad885ad7e6f56d748f117e8bb4aeee35556256c3f3dc60 | 3,609,392 | 0x40–0x3e8b | gzip, 0x3e8b–0x3712fc | 8,835,224 | 0x50c444–0x51075f |
| R1b #31 rebuild | b069a56c693b5e7a06ba4032606e8b302251259d3d3156f9013b22d4d5c343aa | 2,688,320 | 0x40–0x3568 | XZ, 0x3568–0x290504 | 8,859,800 | 0x50d444–0x51175e |

Ranges are half-open. The 64-byte wrappers differ in timestamp, size and CRC fields. Each loads and enters at 0x40008000. The compressed frames are followed by 54, 52 and 60 bytes respectively. The persistent and rebuilt Kconfigs differ in the gzip-to-XZ switch. The raw rebuild also changed code and layout. Historical records identify ARISC voltage tuning and rebuild differences in the proc, audio and display sources. An offset-by-offset binary replacement would combine those changes with relocations and embedded pixels. The cabinet candidate deliberately leaves those historical kernel rebuild changes out. The USB polling change lives in the runtime ramdisk.

The earlier clean-strip fingerprint c6c28764 came from the factory rootfs menu background, resized and cropped by the Logo A renderer. The later R1b kernel baked a Loading label into that composition. The owner kit's persistent #31 kernel has its own 480×800 BGRX frame at raw offset 0x562a18. Its green Loading label sits above the boot-status band. The logical region x=130–669, y=380–449 has fingerprint 72e19a25. Bootstatus snapshots it at startup and draws the existing progress text and bar over it. ARM QEMU with the decoded logo in the early framebuffer layout changed 28,099 RGB channels, all inside that band. Every RGB byte outside it was preserved.

Build bootstatus with the existing mask-only R1b build inputs. Use build-cabinet-ramdisk.py with the pinned local R1b runtime ramdisk and this ARM bootstatus, then pass the pinned kit directory and resulting ramdisk to build-partitions.py. The resulting runtime ramdisk for this test has SHA-256 b58dae096b71303e25c167dcf3d88d7a9fe8ca6c4b2870abd2a8bd9e6fb0ae2b. That packer is a first-cabinet fixture and requires the local R1b archive. A standalone distributed runtime packer remains open.

The builder grew the pinned factory FAT12 filesystem from 4 MiB to 6 MiB inside the 8 MiB NANDC image to hold the kit kernel and ramdisk. fsck.vfat -n passed at 2037/3059 used clusters. U-Boot 2023.01 sandbox loaded 3,609,392 kernel bytes with CRC32 3968f19a and 560,791 ramdisk bytes with CRC32 1d365839. The factory B environment passes its existing NANDD/ext4 arguments without loading the ramdisk. Cabinet testing still has to establish that the Sunxi loader accepts this geometry and that the kit kernel boots the factory rootfs with those arguments.

The packed installer and device adapter ran under ARM BusyBox with QEMU against regular files. Fourteen cases passed, including the stop after C, resume, rejected image pairs, write failure, verified and failed rollback, symlink rejection and refusal to accept fixture overrides in cabinet mode. The explicit cabinet launcher session, mounted-device checks, block flushes, and physical boot remain unqualified. This receipt supersedes the R1b candidate measurements in MIXED-BOOT-RECEIPT.md for the new cabinet candidate.
