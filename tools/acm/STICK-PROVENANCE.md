# Astro City Mini stick and NANDC provenance

The Daytona paced release rows describe the PC-staged Setup payload. The physical stick is tracked separately. The latest archived partial install is the `save-ui-native` package at `a743bd7`. Its seven runtime files are recorded in `save-ui-native-a743bd7/stick-update-manifest.tsv`. Earlier evidence includes the save-UI install receipt, Arm A package and runtime receipts, R315 full-tree PC archive, and two R1b NANDC readbacks. The last complete tree available here predates the partial installs. An inherited row records the archived bytes and is explicitly marked when there is no later verification. Runtime data, ROMs, artwork and mutable saves are outside this executable and script inventory.

Paths beginning `release/`, `usb-boot/` and `vf2-candidate/` are relative to `tools/acm`. Archive paths beginning `r315/`, `r337/` `save-ui-520cb47/` and `save-ui-native-a743bd7/` are under this workstation's ignored `build/daytona` tree. The source version and exact-build status are independent. Historical archived bytes are distinguished from the open replacement build. Historical artifacts without proven correspondence are excluded from the public package until the replacements are qualified.

| Path | SHA-256 | Source and recipe | Evidence |
| --- | --- | --- | --- |
| `boot/batocera` | `3b34b544ba1695aa69c47b84974788583e72f177759680c31d5b81bec2c1c5ec` | Approved owner-local squashfs. The previous `61f010f0` squashfs was derived from historical R315 `0fffca16`. The 5,504,116-byte fallback ELF was replaced by an absolute symlink to the owner-built stick frontend. | Approved 2026-12-28. Owner-local Windows reconstruction matched byte for byte. The PC verified all 31 stick pins after the update. |
| `vf2/runtime/asound.conf` | `eb3d9f5643a947d48dbb118895e21ae9731cd0aed29bfa72f23f7216102279f4` | `708a644` exact `tools/acm/asound.conf` blob. | R315 inherited file. Latest installed bytes are unverified |
| `vf2/runtime/atlas-bank.txt` | `0f313cc39f3f22d0ad8bf81079d6541d266ba1c9994c05adbe8f7c7c69c74d70` | Approved data-only R302 index containing material IDs and entry counts. [Recipe and capture provenance](owner-setup/ATLAS-BANK.md). | R315 inherited file. Latest installed bytes are unverified |
| `vf2/runtime/clock-watch` | `8d0aad85fec6b6247bc998dde8185cff969e819f2c0c0fa4e524fcf289b5f5e8` | Source `0400e46` and the [open helper recipe](owner-setup/build-release-helpers.sh). The approved Debian rebuild passed the recorded and boundary telemetry fixtures. | Advisory SHA256SUMS. Linaro 4.9.4 `-std=gnu99 -Os -static -s -mthumb` produces the same size with a different build ID and a few byte differences |
| `vf2/runtime/compose-icon` | `fde42d5e851dc8a471e91930e7b4f9824da6cda6a7b17cb7eff5556be478fa72` | The [open helper recipe](owner-setup/build-release-helpers.sh) builds `usb-boot/compose-icon.c` with committed stb headers. The approved build produced byte-identical composed artwork across all eight tested title and language combinations. | R315 inherited file. Latest installed bytes are unverified |
| `vf2/runtime/daytona-acm` | `78e287336ba033561c43d16148130681b686c8cf7bba245eba1176955a8663f5` | 9ed4125 built with [build-daytona-release.sh](release/build-daytona-release.sh) and the archived compiled TGP object. | PC-staged paced release. Flags-off matched all three cabinet replays. |
| `vf2/runtime/daytona-lcd-pace.so` | `4efc5f0d88d7ef43852a6afcd52c9e3a97243353c9ebbcb41de8a571404bc0f8` | 25ec4a7 compiled from `vf2-candidate/lcd-pace.c` with the ARM helper recipe. | PC-staged paced release. Evdev passes through with tracing enabled. |
| `vf2/runtime/daytona.env` | `1edc8bba5a51f49b712f44a8342468faeef1c696a697733654c4764634c82a2a` | Historical R315 environment. The accepted replacement is the exact committed `owner-setup/daytona.env` blob, SHA-256 `79e2cade`. | R315 inherited file. Latest installed bytes are unverified |
| `vf2/runtime/env.sh` | `4292e4c2010ec55c7452331900ed442531f173c2deaeff666a55d78ced45ac4e` | `fb94dbb` exact blob under `release/arm-a-env.sh`. | Arm A package manifest |
| `vf2/runtime/evlog` | `22f492d7c5578a2b620c681f87c61fbe855a9b6a8cce84f31d216e591a662f43` | Exact Debian armhf GCC 12.2.0-14 rebuild from `usb-boot/evlog.c` via [the helper recipe](owner-setup/build-release-helpers.sh). | R315 inherited file. Latest installed bytes are unverified |
| `vf2/runtime/lcd-guardian` | `bc6cf05e541be5fef1b908de1b70f1710329d5f68a7f91064dc5bfd13209845a` | `34cf3d9` source and ARM helper recipe [build-helpers.sh](vf2-candidate/build-helpers.sh). Uses `lcd-guardian.c`. | `a743bd7` install receipt and matching staged package hash from `arm-a-fix` |
| `vf2/runtime/lcd-pace.so` | `7895216f5c4bf32d91e95f02d3355fc22498ccbe81504df7e3315022d1669ad6` | `34cf3d9` source and ARM helper recipe [build-helpers.sh](vf2-candidate/build-helpers.sh). Uses `lcd-pace.c`. | `a743bd7` install receipt and matching staged package hash from `arm-a-fix` |
| `vf2/runtime/ld-linux-armhf.so.3` | `2adf0ced7f4b30641a8ab6d7a953bc871bdbab5ce3eca1d1ee2cf180b21f064d` | Exact Debian armhf package match. [Staging recipe and corresponding source](owner-setup/stage-debian-runtime.sh). | R315 inherited library. Latest installed bytes are unverified |
| `vf2/runtime/libatomic.so.1` | `22fe3333e72c5238b5561470aa85c1984bc1cec3f9334a680e61ef7811b03b8c` | Exact Debian armhf package match. [Staging recipe and corresponding source](owner-setup/stage-debian-runtime.sh). | R315 inherited library. Latest installed bytes are unverified |
| `vf2/runtime/libc.so.6` | `4cf55e257b458b440f4240b41ce68f6e0a85a4bc0f4a4b205265065206795e6c` | Exact Debian armhf package match. [Staging recipe and corresponding source](owner-setup/stage-debian-runtime.sh). | R315 inherited library. Latest installed bytes are unverified |
| `vf2/runtime/libdl.so.2` | `e42c3f8c09142f4d55e5baaba3eff5b5dbe5c5d6a117de8c9392405983c8cf26` | Exact Debian armhf package match. [Staging recipe and corresponding source](owner-setup/stage-debian-runtime.sh). | R315 inherited library. Latest installed bytes are unverified |
| `vf2/runtime/libgcc_s.so.1` | `6fd3aac66bb006b1c9b738402ac91bbaaa52a44cbb17c8b1d54062f1a6fff8a3` | Exact Debian armhf package match. [Staging recipe and corresponding source](owner-setup/stage-debian-runtime.sh). | R315 inherited library. Latest installed bytes are unverified |
| `vf2/runtime/libm.so.6` | `df5164f39f04d05fbe796d7b5b7c6d66be3113e612882c7b57bbdaa52f586e84` | Exact Debian armhf package match. [Staging recipe and corresponding source](owner-setup/stage-debian-runtime.sh). | R315 inherited library. Latest installed bytes are unverified |
| `vf2/runtime/libpthread.so.0` | `c7c5089f56dd122797b4393020aa673c5fffde89395e260843e5225671114e02` | Exact Debian armhf package match. [Staging recipe and corresponding source](owner-setup/stage-debian-runtime.sh). | R315 inherited library. Latest installed bytes are unverified |
| `vf2/runtime/librt.so.1` | `353b582e366cf502a639e9e977e642fe3c2f01e9ecfa453b2f8ad98ec5f9e2c9` | Exact Debian armhf package match. [Staging recipe and corresponding source](owner-setup/stage-debian-runtime.sh). | R315 inherited library. Latest installed bytes are unverified |
| `vf2/runtime/mbus-guardian` | `008a844e757346dc21dcb78d366abf1a923375064f376e8b6b0da079bce47ad7` | `0400e46` exact rebuild via `vf2-candidate/build-helpers.sh`, or exact source blob for the shell profile. | R315 inherited binary or script. Latest installed bytes are unverified |
| `vf2/runtime/overlay-games.sh` | `de1cde9dcdc341f25a9dba51f2f445a744255f4455c3c749ed10f5faafd58554` | `34cf3d9` exact shell blob [`overlay-games.sh`](usb-boot/overlay-games.sh). | `a743bd7` install receipt and matching staged package hash |
| `vf2/runtime/profile.sh` | `83297670358f268ee3099d89563f8084716062f91519a3391552bb5bb0ad9e1c` | `0400e46` exact rebuild via `vf2-candidate/build-helpers.sh`, or exact source blob for the shell profile. | R315 inherited binary or script. Latest installed bytes are unverified |
| `vf2/runtime/run-overlay-game` | `00248e38941ace82f521edb3654c5c068149189c3bdd7ec6bc1a1e51d44b2216` | [Release launcher](usb-boot/run-overlay-game) derived from the owner stick readback, with Daytona pacing and 60 Hz retry. | PC-staged paced release. ARM input, display restore and retry gates passed. |
| `vf2/runtime/sim-affinity.so` | `24164583bbace26366362f66b4bf8ef07e61c11f2b5e6debf12fe70bf0f6944f` | `0400e46` exact rebuild via `vf2-candidate/build-helpers.sh`, or exact source blob for the shell profile. | R315 inherited binary or script. Latest installed bytes are unverified |
| `vf2/runtime/vf2-acm` | `8ae35a3ca6e5eb0af3ba1b96b6f0d57555151593aae06cce3b68ade449029bc6` | `acb56a3` source (`a743bd7` in the archived install history), with the cabinet-styled renderer. ARM build via [build-vf2-release.sh](release/build-vf2-release.sh), which delegates the trained build to [vf2-train-release.sh](release/vf2-train-release.sh) with the Arm A environment. | `a743bd7` install receipt and matching staged package hash with passing ARM slot and closed-menu gates |
| `vf2/runtime/vf2-mqreset` | `93c13c9f28a30d0af6875d79c7f4f6270ec689d8bde8dd337775acf0c3b56360` | Exact Debian armhf GCC 12.2.0-14 rebuild from `usb-boot/mqreset.c` via [the helper recipe](owner-setup/build-release-helpers.sh). | R315 inherited file. Latest installed bytes are unverified |
| `vf2/runtime/vf2-supervisor` | `40b6ab2ddb297c3bc0c02d4044143558f3c246273657cc99dbc1cec04dd1033f` | `34cf3d9` exact shell blob [`vf2-supervisor`](usb-boot/vf2-supervisor). | `a743bd7` install receipt and matching staged package hash |
| `vf2/stock/astro` | `ac5b363106134d58cff22c9730fa2de2f2dc7f6bb943e5d3804b7a6b9988c4ff` | `fec47a3` exact shell blob | Partial save-UI install receipt and forward manifest |
| `vf2/stock/hooks/gameapp` | `8c3aa9f12a3dd930c2f4cdf8fdd84f6ba186fccadb5b8e978859cc7d5025fd1e` | `1ea3cb4` exact shell blob in `usb-boot/stock/hooks`. | R315 inherited script. Latest installed bytes are unverified |
| `vf2/stock/hooks/S94vf2diag` | `14947d5628dfef2a3b6b09e04cd9d77b00dec4b21dd9d3807aa276136e98f745` | `8c9475d` exact shell blob in `usb-boot/stock/hooks`. | R315 inherited script. Latest installed bytes are unverified |
| `vf2/stock/hooks/S99vf2diag` | `6782488e42bc4074e4f953f6029fc58eafbabba00d9863198378086e1744aa3e` | `1ea3cb4` exact shell blob in `usb-boot/stock/hooks`. | R315 inherited script. Latest installed bytes are unverified |
| `vf2/stock/hooks/shutdown-detection` | `63a35a01563e79fb11215aca220f733881b7b48a5606056a425e53320f9abb60` | `1ea3cb4` exact shell blob in `usb-boot/stock/hooks`. | R315 inherited script. Latest installed bytes are unverified |
| `NANDC partition` | `01f2ab79bf7dac48c118de90b2cba62ffcc6aa81d61616a9d0c34fbfb355d877` | `26b2ba0`, `9eb07a0` rebuild from archived R1 NANDC image with `release/r1b/build.sh`. | Both NANDC readbacks and R1b package match |
| `NANDC:/UIMAGE` | `b069a56c693b5e7a06ba4032606e8b302251259d3d3156f9013b22d4d5c343aa` | Historical R1b kernel excluded from public Setup. The R1b packer carries the byte-identical archived R1 kernel. Kernel source inputs include `arisc-1400.patch`, `resolved.config`, the Logo A header and `build-logo-a-one-frame.sh`. | Extracted from the R1b FAT image. Kernel build inputs are under `r337/kernel-1400-n31` |
| `NANDC:/URAMDISK` | `8784c25993ff372cacd5c9612317f52f924582368e7c595319e7bc06544bad55` | `26b2ba0`, `9eb07a0` exact rebuild from archived R1 with committed `bootstatus.c`, [extract-strip.py](release/r1b/extract-strip.py) and packer. | Extracted from the R1b FAT image |
| `NANDC:/init` | `9a9b8831fc625699a79b1c9efb5829f19133818dc7c8134034a794ab4931e5e9` | `26b2ba0` exact shell blob `release/r1b/init-release`. | Extracted ramdisk |
| `NANDC:/bootstatus` | `f250dac14b7af5fabd67b13b50158d42b35958bc592b52800bfaa8127d23a5c4` | `26b2ba0` exact ARM rebuild with [extract-strip.py](release/r1b/extract-strip.py). | Rebuilt binary matched both NANDC readbacks byte for byte |
| `NANDC:/usb-poll-delay` | `1c43df9c9433f46c3b29038852ed2d38e6b64127a838e3d646e8e6db306c8758` | `9eb07a0` exact ARM rebuild. | Extracted ramdisk and compiled byte comparison |
| `NANDC:/bs7-stock-wrapper` | `a8076d3d28d21e02012b20eaf7dbf75409a6277134439025f282e368e3305abf` | `9eb07a0` exact shell blob. | Extracted ramdisk |
| `NANDC:/bin/busybox and applet symlinks` | `17aade0fb62f22d8821b6088d4cb984f52fd646f34792e93c38688dc7fd1fc5a` | External BusyBox input inherited from R1, including applet symlink metadata. | Extracted ramdisk. SHA-256 is the BusyBox executable |
| `R1b installation uRamdisk` | `9887bfa6e924c763ab67cbdae8893e0ed1af28e8bc671b21e07be8d28a613237` | `ca6008e` exact rebuild via `release/r1b-installer/build.py` with archived installer template. | PC installer archive and device receipt. The installed partition is listed above |

The historical Arm A reproducer consumes the original archived renderer, host and PGO artifacts. The save-UI release recipe compiles the four ported features from the branch and trains fresh PGO. Original experiment-only PCM pointer probes, wake-on-publication, selector tracing, and boot diagnostic renderers are outside the shipped port. The EGL test fixture is used only for offline gates.

The [R1b build](release/r1b/build.sh) accepts the archived R1 NANDC image, the local Logo A PNG, the local Inter font, and an output directory. [The extractor](release/r1b/extract-strip.py) uses Python and Pillow to check both source files and generate the ignored `strip-data.h` in the output directory. The expected LF header SHA-256 is `c2cbbf72ec0152ecf42db83338989b032e1c59b780226b91bd7e0d389192d6a4`. The ARM build checks the resulting executable hash. The generated header, executable and packed image matched the R1b artifacts, and the executable and image matched both installed NANDC readbacks.

The R1b build reproduces the installed NANDC payload using the verified archived R1 image as input. It builds both shipped custom helper executables from source and checks the unchanged R1 kernel and initramfs members before packing. The earlier kernel and installer source lineage remains listed separately.

## USB squashfs payload

These are the historical members of the archived R315 `boot/batocera` squashfs. Debian runtime libraries in its `lib/` directory match the eight individual runtime-library hashes already listed. The `/bin/sh` entry is a symlink to BusyBox. The latest on-stick copy of this squashfs is unverified.

| Member | SHA-256 | Source and recipe |
| --- | --- | --- |
| `/sbin/init` | `f6ee961632dcb29fd3405790dbbb63ee32b388770706ffaa5ce06e58b56488d8` | Exact `409ef71` blob in `usb-boot/init`. |
| `/bin/busybox` | `189fe7e40251a79bc029db93edd78ffed0c70cd319ab5dee2603ae7fdb267a2a` | External input. |
| `/opt/vf2/asound.conf` | `eb3d9f5643a947d48dbb118895e21ae9731cd0aed29bfa72f23f7216102279f4` | Exact `708a644` blob in `tools/acm/asound.conf`. |
| `/opt/vf2/compose-icon` | `fde42d5e851dc8a471e91930e7b4f9824da6cda6a7b17cb7eff5556be478fa72` | The same approved source build as the runtime member. The squashfs repack changed only this entry. |
| `/opt/vf2/env.sh` | `09638357c4db8ad9838933474a0c8caf9d08ba89fadc29d068c7c84dc4e634d3` | Exact historical Git blob `e823f5d3` from `90b5872`. |
| `/opt/vf2/evlog` | `a54adab2b5a15d3f516f8d22803a6872e412cfb1ef8ac4a1d9e4f7288b135723` | Exact rebuild of the historical fallback from `38daf8a` using [the helper recipe](owner-setup/build-release-helpers.sh). It retains the historical behavior for `-p`; runtime evlog is the separate `22f492d7` build. |
| `/opt/vf2/run-vf2.sh` | `b060d867dade01adcf793651ec13fe00cf8098af21634f32b70c762675259de4` | Exact historical Git blob `b1971b59` from `90b5872`. |
| `/opt/vf2/switchroot` | `3f68694f4ae57ba72f2297a9f2ee5d1ebc524c48674107abf682db0502ee931f` | Exact Debian armhf GCC 12.2.0-14 rebuild using `-O2 -static -mcpu=cortex-a7`. See [the open helper recipe](owner-setup/build-release-helpers.sh). |
| `/opt/vf2/vf2-acm` | `97cdff23367f72301ee18ec5d6c106fed1879d60a397d62854c156098f7973f8` | Historical ROM-derived fallback ELF excluded. The accepted owner-local squashfs uses a symlink to the executable Setup builds from the owner's ROMs. |

The `a743bd7` install binaries include the save-window fix now at `d3658c3`. The LCD guardian, preload and three launcher scripts were installed together from the historical `b797374` artifacts, whose source is now at `34cf3d9`.

## Owner-setup stick staging

The owner update's boot/batocera is a repack of the SHA-256-pinned R315 boot/batocera archive above. [The committed patch recipe](owner-setup/build-kit-stick-update.py) extracts it, verifies the exact upstream init blob, applies the owner cap initialization, adds the committed early hook, and repacks with XZ. The remaining squashfs content is inherited from the archive and retains the provenance limits in the table above.

The recipe accepts the exact fork/main tools/acm/usb-boot/run-overlay-game blob at 5303b55, SHA-256 83af35227ec40d6b0a9a09a3c322e886fecb215ba28a8606163a972ea09101ca. Its launcher delta covers cap selection, frequency and cooling checks, voltage telemetry, the fallback receipt and VF2 adaptive frame skip. The generated TSV records the archived old and staged new hashes of every updated file. Compare the old squashfs hash to the physical stick before copying.

The approved pacing update replaces the historical arm A env with SHA-256 f3fab7edf64777a60210825eb75f88716be1b63a891652af3b07c8a1c5561575. The VF2 release build copies its committed release/arm-a-env.sh to the output as env.sh and validates it with release/check-stick-env.sh. The check requires VF2_PRESENT_AT_TICK=1 and VF2_PACE_SPIN_US=1000. The historical hash in the inventory remains the pre-pacing reference. These settings apply to the VF2 launch path.

The approved `8376c767` squashfs preserves 38 of 39 extracted entries byte for byte, including mode, owner and timestamp. The changed entry is `/opt/vf2/vf2-acm`, formerly an ELF with SHA-256 `97cdff23?`, now a symlink to `/boot/vf2/runtime/vf2-acm`. The owner backup `nandd:/bin/busybox.nosuid` matches the squashfs BusyBox. Replacing the four blanked XZ streams in the public template with the owner's local file reproduces the approved pin. The splash and its text originate in NANDC, separately from the squashfs.

## Public release provenance decisions

The verified stock NANDD uses glibc 2.29. It does not contain any of the
eight pinned runtime libraries. The matching ACM-CFW installer also has
different BusyBox, loader, libc and libm bytes and lacks the remaining
matching runtime members. Its #31 persistent kernel and NAND B prefix
remain owner-kit inputs. The squashfs BusyBox exactly matches
`nandd:/bin/busybox.nosuid` and stays an owner-local input.

All eight accepted libraries match Debian's `libc6-armhf-cross
2.36-8cross1`, `libgcc-s1-armhf-cross 12.2.0-14cross1`, and
`libatomic1-armhf-cross 12.2.0-14cross1` verbatim. The staging recipe copies
the files, Debian copyright notices, and checksum-verified corresponding
glibc, GCC and cross package sources. It checks the accepted hashes
before and after staging. The same source and notices cover the duplicate
runtime libraries in the squashfs. Include the matching glibc sources and
distribution compliance materials for statically linked helper builds.

The approved helper update replaces clock-watch, runtime compose-icon,
and squashfs compose-icon with reproducible source builds. The
squashfs evlog builds byte for byte from its historical committed source,
and the atlas bank regenerates from local replay key captures without a
hash change. The squashfs template still excludes the owner's BusyBox,
and the accepted rebuilt image materializes to `3b34b544` on Windows.
