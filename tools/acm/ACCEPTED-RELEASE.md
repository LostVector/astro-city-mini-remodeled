# Accepted release: pinned flags, results and the no-regression checklist

This file is the single source of truth for what the user has accepted on the stick. Anything new for the stick (a binary, launcher, env, boot file or NAND image) must come with this file's checklist filled in. Change this file only when the user accepts a new state. Record the date, what changed and why in the changelog at the bottom.

## 1. Pinned stick files (accepted 2026-12-28)

These are the SHA-256 hashes of every runtime and boot file on the user's stick, `vf2/runtime/` and `boot/`. Every file in a new release must either match this list or appear in the checklist's change table.

```
3b34b544ba1695aa69c47b84974788583e72f177759680c31d5b81bec2c1c5ec  boot/batocera
eb3d9f5643a947d48dbb118895e21ae9731cd0aed29bfa72f23f7216102279f4  vf2/runtime/asound.conf
0f313cc39f3f22d0ad8bf81079d6541d266ba1c9994c05adbe8f7c7c69c74d70  vf2/runtime/atlas-bank.txt
52ed4682304b4ccedbecbe2fcbe93e61691f450dc8f8dd538debdde3b481a62d  vf2/runtime/bw-watch
8d0aad85fec6b6247bc998dde8185cff969e819f2c0c0fa4e524fcf289b5f5e8  vf2/runtime/clock-watch
fde42d5e851dc8a471e91930e7b4f9824da6cda6a7b17cb7eff5556be478fa72  vf2/runtime/compose-icon
79e2cadeb78673f07b3620cb0cac76da1d7a502336324d340d498bc87bc23c16  vf2/runtime/daytona.env
78e287336ba033561c43d16148130681b686c8cf7bba245eba1176955a8663f5  vf2/runtime/daytona-acm
4efc5f0d88d7ef43852a6afcd52c9e3a97243353c9ebbcb41de8a571404bc0f8  vf2/runtime/daytona-lcd-pace.so
23fcae76a380d3f3a4a35396ee2c7ebbd32ad03a6c7f3ff6ff42507ef442b71b  vf2/runtime/de-scale-guardian
f3fab7edf64777a60210825eb75f88716be1b63a891652af3b07c8a1c5561575  vf2/runtime/env.sh
22f492d7c5578a2b620c681f87c61fbe855a9b6a8cce84f31d216e591a662f43  vf2/runtime/evlog
e6434de399b27af773b542a9000c983beb27550d1534c09a9a5cfa9456f2a700  vf2/runtime/kit_opp_actuator.ko
bc6cf05e541be5fef1b908de1b70f1710329d5f68a7f91064dc5bfd13209845a  vf2/runtime/lcd-guardian
7895216f5c4bf32d91e95f02d3355fc22498ccbe81504df7e3315022d1669ad6  vf2/runtime/lcd-pace.so
2adf0ced7f4b30641a8ab6d7a953bc871bdbab5ce3eca1d1ee2cf180b21f064d  vf2/runtime/ld-linux-armhf.so.3
22fe3333e72c5238b5561470aa85c1984bc1cec3f9334a680e61ef7811b03b8c  vf2/runtime/libatomic.so.1
4cf55e257b458b440f4240b41ce68f6e0a85a4bc0f4a4b205265065206795e6c  vf2/runtime/libc.so.6
e42c3f8c09142f4d55e5baaba3eff5b5dbe5c5d6a117de8c9392405983c8cf26  vf2/runtime/libdl.so.2
6fd3aac66bb006b1c9b738402ac91bbaaa52a44cbb17c8b1d54062f1a6fff8a3  vf2/runtime/libgcc_s.so.1
df5164f39f04d05fbe796d7b5b7c6d66be3113e612882c7b57bbdaa52f586e84  vf2/runtime/libm.so.6
c7c5089f56dd122797b4393020aa673c5fffde89395e260843e5225671114e02  vf2/runtime/libpthread.so.0
353b582e366cf502a639e9e977e642fe3c2f01e9ecfa453b2f8ad98ec5f9e2c9  vf2/runtime/librt.so.1
924bff3270f73871629271c20b1df420baf5927127cb75e99aa4730e8f96efc0  vf2/runtime/mbus-guardian
de1cde9dcdc341f25a9dba51f2f445a744255f4455c3c749ed10f5faafd58554  vf2/runtime/overlay-games.sh
83297670358f268ee3099d89563f8084716062f91519a3391552bb5bb0ad9e1c  vf2/runtime/profile.sh
00248e38941ace82f521edb3654c5c068149189c3bdd7ec6bc1a1e51d44b2216  vf2/runtime/run-overlay-game
24164583bbace26366362f66b4bf8ef07e61c11f2b5e6debf12fe70bf0f6944f  vf2/runtime/sim-affinity.so
8ae35a3ca6e5eb0af3ba1b96b6f0d57555151593aae06cce3b68ade449029bc6  vf2/runtime/vf2-acm
93c13c9f28a30d0af6875d79c7f4f6270ec689d8bde8dd337775acf0c3b56360  vf2/runtime/vf2-mqreset
a3bd68ccbbd76155b0c49c24bafe3cc53a285fa06e4a4d26cdfe63fd368537a7  vf2/runtime/vf2-supervisor
```

NAND B is `b5700e29`. C uses the [owner-stock-splash-v2 recipe](owner-setup/owner_splash.py). This unit's owner-built C is `3b55636474b5996ab117f3bedd8b6797a504eb37a8339bb5bbf21233adb3f91e`. Its factory B and C are `0ea0a7b9` and `17384579` respectively.

## 2. Pinned behavior and flags

| Area | Accepted setting | Where it is set | Why / accepted on |
| --- | --- | --- | --- |
| VF2 clock | 1344 MHz at 1.400 V; 1200 MHz/1.320 V idle | nandc kernel #31, `/etc/vf2-opp-cap` | R337, 2026-12-19 |
| VF2 speed | sim locked to 57.52 Hz; a late frame repeats the image, the game never slows | env.sh, R329/R330 | user rule 2026-12-15 |
| VF2 panel | 57.52 Hz LCD retime: lcd-guardian on-session + lcd-pace.so | run-overlay-game | R273/R276 |
| VF2 controls | arcade button order: GPK + volume (Coin+Z / Coin+C), exit Start+Coin | vf2-acm | R303/R304; must never regress |
| Daytona panel | 57.52 Hz retime via daytona-lcd-pace.so + guardian; falls back to stock 60 Hz on failure | run-overlay-game (`DAYTONA_FIXED_PACING=1`, `VF2_PRESENT_AT_TICK=1`) | user chose it 2026-12-27 |
| Daytona draw | adaptive draw **off** (`DAYTONA_ADAPTIVE_DRAW` absent); only the fixed-pacing backlog skip remains | daytona.env | user go 2026-12-28 ("fix 1 right now") |
| Daytona TGP | `DAYTONA_TGP_QUANTUM_US=400` (3D updates on every race tick) | daytona.env | verified 2026-12-27 on all 3 courses |
| Daytona steering | Saturn '95 digital ease (`digital_race`); course/transmission selectors debounced | daytona-acm | R308 |
| Daytona pedals | Saturn '95 accumulators (throttle +10/20 Hz tick, release plateau above 176) | daytona-acm | R323 (release plateau under review) |
| Daytona initials | `DAYTONA_PANEL_NAME_ENTRY=1`: one letter per tap, gas confirms | run-overlay-game | 2026-12-27/28 |
| Daytona assists | all off (`DAYTONA_ASSIST_*` unset) | run-overlay-game | user unsure about input changes |
| Daytona extras | `DAYTONA_STOCK_OVERLAY=1`, atlas preload + bank on | run-overlay-game | R302 |
| Diagnostics | no capture or trial files on the stick (`daytona-capture.env`, `daytona-trial.txt`, `daytona-bench.run` absent) | n/a | 2026-12-28 |

The full daytona.env (`79e2cade`) and env.sh (`f3fab7ed`) are pinned by hash above. Any line added, removed or changed in either one counts as a flag change and goes in the checklist.

## 3. Accepted results (live, real launch path)

These are measured from the stick, launched from the stock menu with the shipped files. They are the baselines a new release must not fall below. Results from benches, QEMU or `--full-draw` runs **don't count** here.

| What | Accepted value | Source |
| --- | --- | --- |
| Daytona guest rate (race) | 57.53 ticks/s | passive capture 2026-12-28 (`build/daytona/passive-capture/results-20261228`) |
| Daytona presented frames (race) | adaptive on (superseded): 50.5 swaps/s, 12.2% no-swap, p50/p99 17.45/35.04 ms. Adaptive off: **unmeasured live**; offline model ~57.4 swaps/s with more late presents | same |
| Daytona audio | 2 recovered underruns in about 100 s | same |
| Daytona controls | coin/start/steer/gas/brake/shift/view respond; course + transmission selectors; initials entry; exit to menu | user play 2026-12-27/28 |
| VF2 | Dural live skips 754/23,100 and 643/18,600; input-to-pan p50/p95 47.98/50.94 ms | EXPERIMENT-LOG "Adopted baseline; performance target open" |
| VF2 controls | GPK, volume, pause/save/load, exit | user acceptance 2026-12-27 |
| Boot | no stick → stock menu; stick → "Starting from USB..." → enhanced menu | acceptance 2026-12-27 |
| Temperature | Daytona ≤ 49 °C, VF2 ≤ 67 °C observed | receipts |

## 4. Ship checklist (fill in a copy for every change; no stick write until every line is answered)

1. **Manifest diff:** list every file whose hash differs from section 1, with its old and new hash, its source commit, and a one-line reason. Any extra or missing file is an error unless it's listed.
2. **Flag diff:** diff daytona.env, env.sh and the env exports in run-overlay-game against the accepted ones. Every changed flag needs a reason, and changes to section 2 rows need the user's go before shipping.
3. **Built from the newest commit:** the binary hash is reproducible from the named commit (not a scratch build), and it is the newest intended build ([flash-latest-build-check]).
4. **Same configuration as measured:** every result claimed for the change was measured with the exact shipped env and launcher, with no bench-only flags (e.g. `--full-draw`, fake input devices).
5. **Controls preserved:** an input replay through a real evdev path reaches the guest for every control in section 3 (verify-controls-on-binary-swap). The fixtures must use real device identities.
6. **Results preserved:** for each row in section 3, state whether the change can affect it. If it can, give the new measured value; it must be ≥ the accepted value (or ≤ for latency/underruns/temperature) within noise. If it hasn't been measured, say "unmeasured", and the user decides whether to ship.
7. **Fallback/rollback:** the previous files are kept on the PC with their hashes, and the restore steps are written down.
8. **Clean stick:** no trial, bench or capture files are left behind after the change.
9. **Update this file** when the user accepts the result.

[Owner-local splash C checklist](OWNER-SPLASH-C-CHECKLIST.md)

### Owner-local menu art candidate (pending cabinet acceptance)

Source commit `698e01ee52938de5bccf625bbe46b96fe3dc8f3d`.
The accepted pins in section 1 remain the rollback authority.

| Runtime file | Accepted SHA-256 | Candidate SHA-256 | Reason |
| --- | --- | --- | --- |
| `compose-icon` | `fde42d5e851dc8a471e91930e7b4f9824da6cda6a7b17cb7eff5556be478fa72` | `fd411f5b95ff215268bbb96267489c0459033604bc94e3a0622e5081764193dd` | Read-only scanout, idle input watch and title-card composition |
| `overlay-games.sh` | `de1cde9dcdc341f25a9dba51f2f445a744255f4455c3c749ed10f5faafd58554` | `7946e2e22dac0f1f7beb0dfc2e21a895e6f793fa13888f2d38058804ce02832f` | Match either verified title-frame digest, preserve custom art and publish after exit |
| `run-overlay-game` | `00248e38941ace82f521edb3654c5c068149189c3bdd7ec6bc1a1e51d44b2216` | `04158082983731b410808b86cc251a8199bee0c09783b8a962e19e868c8d1b5d` | Start and reap the sampler alongside the unchanged game command |

1. **Manifest.** The three runtime files above are the candidate delta.
   VF2 `8ae35a3c`, Daytona `78e28733`, the supervisor and boot image retain
   their accepted pins. Setup generates menu images and a per-title fallback
   manifest on the owner's stick after verifying the NAND backup.
2. **Flags.** The accepted `daytona.env`, `env.sh` and game launch exports
   are unchanged. The candidate starts the input observer without waiting
   on it. It composes and publishes only after game exit.
3. **Build.** Build `compose-icon` with `build-release-helpers.sh`.
   Preserve the accepted boot image and use the two runtime scripts from the
   source commit alongside the rebuilt compositor. The ARM helper was
   reproduced byte for byte and its existing badge operation matched in all
   eight fixtures.
4. **Measurement.** The 57.52 Hz A2 RAM calibration at 1200 MHz produced
   two repeated title hashes per game. That run used a diagnostic sampler.
   The actual USB release launcher and its new sampling path remain unmeasured.
5. **Controls.** The observer reads evdev independently and exits on first
   input. The fixture covered input cancellation, match, retry on a later
   cold launch and custom-art preservation. Real cabinet control replay with
   the candidate remains pending.
6. **Results.** Daytona guest rate, displayed frames, audio, controls and
   temperature are unmeasured with the candidate. VF2 pacing, latency,
   audio, controls and temperature are unmeasured with the candidate. Its
   stock-menu return and cold boot are also unmeasured. The existing badge
   fixture, Setup mock, and static art comparisons passed offline.
7. **Rollback.** The three accepted files and their hashes are archived
   under `build/daytona/public-release-readiness/owner-menu-art-review/accepted-rollback`.
   Restore those files as a group and verify each hash. Use the owner's
   archived `vf2/stock/images` tree to restore prior art if requested.
8. **Stick cleanup.** No candidate stick writes occurred. At qualification,
   verify the stock image tree has 40 PNGs, no partial publications remain,
   and no raw scanout data, bench or capture files are on the stick. Keep the
   completion receipts with the published images.
9. **Acceptance.** Pins and changelog stay unchanged until the owner accepts
   the cabinet result.

Setup recreated 32 static cards pixel for pixel from the verified backup and
used eight text-only cards where the published placeholders could be replaced.
The generated replacements for those eight slots use one captured title
image per game. The archived owner cards include distinct gameplay images
and stay preserved by the installer. The private side-by-side comparison
and ROM/stock-image scan receipts stay on the review PC.

## Changelog

- 2026-12-28: file created from the user's stick after the Daytona 57.52 Hz pacing + initials install (daytona-acm `78e28733`, run-overlay-game `00248e38`, daytona-lcd-pace.so `4efc5f0d`).
- 2026-12-28: restored the user's 40 local menu-art PNGs (`vf2/stock/images/...`) from the PC archive `local-menu-art`. All 40 hashes were verified on the stick, and the placeholder copies were archived. Art stays local-only, so it is not in the release package or git. The runtime manifest is unchanged.
- 2026-12-28: removed `export DAYTONA_ADAPTIVE_DRAW=1` from daytona.env (`1edc8bba` → `79e2cade`), with the user's go. Checklist: only that file changed. Flag diff = that one line. Binary/launcher unchanged (`78e28733`/`00248e38`). From source (daytona-mini-trial 25ec4a7, acm_main.cpp ~2205-2222/2725), adaptive_draw only gates the predictive skip; the backlog deadline skip comes from `DAYTONA_FIXED_PACING`, and `input.poll` runs every tick, so the controls path is untouched. The launcher never sets ADAPTIVE. Presented frames and audio underruns are unmeasured live; the user accepted shipping before measuring. Rollback: the previous daytona.env is saved under `build/daytona/release-adaptive-off/before/`.
- 2026-12-28: approved the boot squashfs pin `8376c767`. The immediate predecessor was `61f010f0`, derived from the historical R315 archive `0fffca16`. One entry changed. `/opt/vf2/vf2-acm` is a symlink to `/boot/vf2/runtime/vf2-acm`. Setup can reproduce the new squashfs using BusyBox from the owner's NANDD backup. The PC verified all 31 pins after writing the stick. The previous boot file is archived on the PC.
- 2026-12-28: accepted owner splash recipe `owner-stock-splash-v2` and this unit's C `3b556364`, replacing `6761c877`. The owner confirmed the factory logo is centered on the cabinet. The factory raster is unshifted, and the status text and bar center at logical x=400. The PC archived the Setup journal and verified both new C readbacks, unchanged B and the successful commit.
- 2026-12-28: approved source-built helper payload. Boot changes from `8376c767` to `3b34b544`, runtime compose-icon from `584965f5` to `fde42d5e`, and runtime clock-watch from `685f54d8` to `8d0aad85`. The source-built squashfs evlog exactly matches `a54adab2`; the squashfs repack changes only the compose-icon member. Eight menu PNGs, five clock-watch fixtures, and both evlog modes passed. Cabinet PASS: the owner confirmed the menu icons look correct and both VF2 and Daytona start. The PC verified all 31 pins after the update. Gameplay, audio, and thermal behavior were outside this smoke test. Game and launcher flags did not change. The atlas bank stays at `0f313cc3`.
