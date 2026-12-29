# Owner stock splash C qualification

The initial baseline C was `6884253b`. This section records the first offline candidate the owner selected on 2026-12-28. Its left shift was corrected in the cabinet result below. The unit-specific C digest is `6761c8774c026ee3edf0b1fb120dae0db8303d12bbe4ebe4056db3bb5049e368`. The recipe identifier is `owner-stock-splash-v1`. The owner image and extracted pixels stay on the PC.

1. **Manifest diff.** C's UIMAGE is `c0576c229543c96432e219d34baa6c6b84c9fb628a0e1e7934fdf6031eaccdf8` and replaces the green painter with the owner’s factory raster. C's URAMDISK is `21b2c4ff50d87589eabd9d709b017e690fc915ab8404797f1053b67ffab80503` and changes the bootstatus text and progress track. The approved stick squashfs pin is a separate change. A, B and D–G are outside this C update.
2. **Flag diff.** Existing game flags and launchers matched their pinned digests in the staged package. The new compile-time flag selects the standalone bootstatus presentation.
3. **Reproduction.** The [PC recipe](owner-setup/owner_splash.py) and frozen Setup worker independently reproduced the candidate. The PC verifies the digest manifest for all seven backup partitions before reading the factory UIMAGE.
4. **Test configuration.** ARM QEMU rendered the physical 720×480 window with the exact production text masks. System QEMU on Orange Pi PC reproduced the owner painter in decompressed guest memory after a test-only UART shim. It did not reach an Astro City Mini menu. ARM userspace replay of the exact init passed stock, USB, USB kmsg fallback, slow USB and external non-storage routes. None of these receipts is a cabinet boot.
5. **Controls.** The owner splash operates before the game binaries or input mappings. A live control check was outside the offline test.
6. **Results.** Game rates, audio, controls, temperature and live boot timing are unmeasured for this image. Boot presentation is the change. The ARM rendered status uses the visible-panel center and leaves the clipped portrait rows outside the draw region.
7. **Rollback.** The PC retains the prior owner C and verified seven-partition factory backup. The fixture update and rollback touched only C, with two C readbacks and B verified before and after. This was the initial fixture check. See the cabinet session qualification below for the new pair.
8. **Clean stick.** No physical stick or NAND changes were made during qualification.
9. **Acceptance.** The owner chose the visual option. The production C pin remains at the existing image until a separately approved cabinet result.

## Cabinet session qualification

The Setup RAM payload accepts the exact owner C transition from 6884253b
to 6761c877 with the pinned production B. The owner-update-C journal
records the seven-partition backup check, C write intent, two C readbacks
and commit. When a later boot finds an interrupted write, it restores and
verifies the previous C before permitting a retry. Initial live-pair
mismatches stop before a write.

The ARM QEMU replay used file-backed NAND and the exact extracted Setup
RAM payload. An injected power cut after a partial C write exercised the
next-boot rollback. The retry committed and left the other six partitions
unchanged. The replay then recognized the new installed pair and restored
all seven factory hashes. The Windows FEL dry run verified the six-command
RAM transfer sequence. A separate cabinet receipt is required for physical
write verification.

Factory restore uses the pinned splash C on the stick as its recovery
source when the cabinet currently has that C. Preserve the proposal and
the original factory backup until restore or reinstall archives them.

## Centered recipe accepted on 2026-12-28

The owner confirmed centered placement on the cabinet with recipe
`owner-stock-splash-v2` and unit-local C SHA-256
`3b55636474b5996ab117f3bedd8b6797a504eb37a8339bb5bbf21233adb3f91e`.
The production kernel embeds the original raster byte for byte at its
factory coordinates. The production and maintenance status use x=400.
The C transition starts at `6761c877`. The exact RAM payload passed the
partial-write rollback, two-readback retry, and factory-restore replay.
The live stick journal will be checked on its next PC insertion.
