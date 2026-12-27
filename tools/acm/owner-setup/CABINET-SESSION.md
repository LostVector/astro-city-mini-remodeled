# Cabinet owner-setup approval script

**Status: HOLD.** Before any NAND write, the kit RAM arm must pass the paired [Dural gate](RAM-ONLY-SESSION.md), followed by separate approval of this NAND session. This procedure requires explicit approval before connecting, flashing, erasing or power-cycling the cabinet. The installer defaults to regular files. Cabinet mode requires a separately reviewed RAM launcher, explicit approval, an unmounted NAND device set, and a canonical job directory on the designated writable stick. Keep the verified owner backups, the bootstrap kit and the recovery route available on the PC before starting. Install and uninstall checkpoints are test-only and require the operator to explicitly resume from the journal.

**Approval requested for the read-only dump first.** The RAM qualification passed. The maintenance payload has passed offline ARM job replay and awaits its first read-only cabinet run. Review the separate NAND writes only after that run and PC archive verification.

For every FEL entry, shut down normally, switch OFF, unplug the PC end of the power/data cable, and insert the designated session stick into 2P while the Mini is off. Leave the Mini end connected. Set the switch ON while the PC end is unplugged. The host starts one approved listener and relays LISTENING. Only then plug the PC end in once. Confirm A33 with FEL ver before issuing the reviewed RAM transfers. For a normal boot, shut down and switch OFF, unplug the recovery cable from the PC, remove or insert the stick as specified, connect normal power, then switch ON. Switch OFF before changing the stick again.

| FEL entry | Stick job | NAND write | What to check next |
| --- | --- | --- | --- |
| 1 | dump | None | The screen shows BACKING UP NAND, then DONE - UNPLUG. Copy all seven files to the PC and verify before arming a write job. |
| 2 | restore-C | Factory C to /dev/nandc | After DONE, normal boot without stick checks enhanced B plus factory C. |
| 3 | restore-B | Factory B to /dev/nandb | After DONE, normal boot without stick checks factory menu, stock game, sound and saves. |
| 4 | install-checkpoint | Production C to /dev/nandc | After DONE, normal boot without stick checks stock B plus production C, the owner power-loss checkpoint. |
| 5 | install-resume | Production B to /dev/nandb | After DONE, check enhanced boot with stick and factory fallback without it. |

The dump has its own entry because the PC archive must be verified while the Mini is off. Both mixed boots are retained because they test two different B/C combinations. A FAILED - CODE screen ends the session. Switch off and preserve the stick for inspection before another boot or write.

### Host and stick setup

Use the same reviewed FEL manifest for each entry. The maintenance ramdisk SHA-256 is `c5a3f24d1f9444409b8aa10de9074985d2e365c337f16d57ec2bfce6ef4e31a6`. Use the pinned #31 kernel and NAND-arguments memboot already recorded in that manifest. The job launcher mounts proc, sysfs, devtmpfs and the designated FAT volume at /boot. It admits no mounted NAND device. The runner executes the same six RAM commands on every approved entry.

```powershell
python run-kit-arm.py <maintenance-fel-review.json> <new-receipt.txt>
python run-kit-arm.py <maintenance-fel-review.json> <new-live-receipt.txt> --run
python archive-maintenance-dump.py <stick-drive>/vf2/maint/dump <new-PC-archive-path>
```

Run the second command only after approval and the cold-state confirmation. Stage the reviewed production target folder under owner-setup/kit-production and the original factory B/C images under vf2/maint/factory. Put a single ASCII job name in vf2/maint/job with either no line ending or one LF. Start with dump. Verify the new PC archive against all seven SHA256SUMS entries. Only then copy its generated pc-verified file to vf2/maint/pc-verified and stage restore-C. Leave each action log in place. The maintenance payload refuses a repeat action with an existing log. Retain all logs and the install journal on the PC.

0. **Kit RAM gate passed.** Boot fe69526c produced two normal 1344 MHz runs at 1,400,000 µV in kit-module mode with zero cooling, matching game hashes and two unchanged NAND B/C reads. Paired pacing passed against both R1b captures, 073a8811 and 4fafd720. The operator saw DIAGNOSTIC RUNNING. The post-replay receipt identifies stock astromenu PID 911 and supervisor PID 607, with the idle cap back at 1200 MHz. The early log records the NAND partition map and read-misc rc=0.
1. **Full read-only dump.** With the agreed read-only RAM session, copy `nanda.img` through `nandg.img` to a new PC directory and record model, sizes and SHA-256. Read `nandb` and `nandc` a second time and require exact pairwise equality. Compare the currently installed C with the approved R1b reference and compare the prefix and tail of B against the expected legacy prefix and owner factory tail. Stop on mismatch or missing recovery media. The legacy-installed pair is enrolled for this cabinet restore only after this inspection. The general already-installed pair is the verified pair generated by our reviewed builder.
2. **Independent recovery before first write.** Confirm the intended FEL/recovery route remains reachable even with a bad environment. Verify the original 20261116 stock B/C backups, the live B/C rollback pair, and the hashes of both install candidates. Record the operator-approved physical stick by model, serial/location and capacity, and confirm the 2P port. If independent recovery cannot be demonstrated, stop before step 3.
3. **Factory restore checkpoint.** From the reviewed recovery ramdisk write only factory `nandc.img` to `/dev/nandc`. Flush and reopen twice and record both SHA-256 readbacks in restore-C.log. Compare each against the factory image. Leave live enhanced B untouched. Save a verified checkpoint receipt and deliberately power-cycle without the stick. Confirm the enhanced B plus factory C falls into the factory menu. A boot failure stops the experiment and uses approved recovery to restore the pre-test pair.
4. **Complete factory restore.** Re-enter the installer in the approved recovery session. Re-read C and B to confirm the checkpoint. Write only factory `nandb.img` to `/dev/nandb`. Flush and reopen twice and record both SHA-256 readbacks in restore-B.log. Compare each to the exact factory B. Re-read C to confirm the pair. Power on without the stick and verify factory menu, a stock title, audio, settings and the existing save view.
5. **Prepare the designated test stick.** Use the same wizard and release payload qualified against a disposable FAT32 VHD/image on Windows. Erase only the expressly approved physical stick. Record its verified FAT geometry and file hashes after writing `boot/`, `vf2/runtime/`, authorized stock overlay inputs, both owner ROM ZIPs and empty save directories. Never distribute the cabinet dump or ROMs with the release.
6. **Install checkpoint.** Start a new journaled install on the factory unit, verify the full pre-write backup and compare the live pair to the factory manifest. With the debug stop enabled, write only candidate `nandc.img` to `/dev/nandc`. Flush and reopen twice and record both SHA-256 readbacks in install-checkpoint.log. Compare each with the candidate. Verify that the FAT UIMAGE is the pinned kit persistent #31 kernel. Before reboot, record the stock B hash and verify its normal command will pass the stock NANDD/ext4 arguments without a ramdisk. The compact candidate preserves the factory FAT boot sector and geometry. This checkpoint still verifies that the cabinet bootloader reads the pinned kit UIMAGE and reaches the stock NANDD root. No B write is allowed before reboot. Remove the stick while powered off and deliberately power-cycle to verify stock B plus new C reaches the factory rootfs and menu. Record screen, stock-game audio and absence of rootfs writes from the installer. Stop and recover if this boot fails.
7. **Resume install.** Reconnect using the reviewed RAM entry and supply the same journal and stick. Verify staged candidates, original backup and the mixed live pair. Write only candidate `nandb.img` to `/dev/nandb`. Flush and reopen twice and record both SHA-256 readbacks in install-resume.log. Compare these to candidate B and verify candidate C again before committing. Any failure before verified completion restores only modified B/C from the appropriate checkpoint backup, flushes, and reads each restored partition twice. An unverified rollback halts without reboot.
8. **Candidate VF2 gate and acceptance.** Repeat the identical short Dural run only after the candidate operating point is validated. Verify the pinned kernel identity and the single-row actuator acknowledgment before the boosted run. Record the active 1344 MHz clock, cooling state and regulator readback, then confirm teardown returns to the idle clock and rail. The kit RAM run observed 1.40 V. Keep the requested point at or below 1.40 V. Stop and restore the verified baseline on unstable clocks, cooling intervention, display or audio regression, crashes, or a repeatable increase in steady intervals or deadline misses outside baseline repeat variation. Run the existing full Dural replay before release approval, then restore and verify the interactive release.

   **Functional acceptance.** Unplug the PC after the receipt and safe handoff. Boot with the stick. Verify enhanced menu entries, VF2 and Daytona gameplay and sound, Save then in-game Load in each game, persistence after reboot, and the USB mount in read-only mode during normal play. Save writes are restricted to the two game save directories. Power off, remove the stick and boot again to verify the factory menu, stock game and factory saves. Record that the kit kernel logo is upright and that the status and progress bar appear in the clear band below its green Loading label.
9. **Backup import.** Return the stick to the PC and import the original `nanda`–`nandg` backup, readbacks and journal. Independently verify every SHA-256 and compare the factory pair to the approved baseline before enabling uninstall. The PC may write the verified archival copy and receipt. The Mini NAND is untouched during import.
10. **Optional uninstall, separately approved.** First save a full verified read-only enhanced backup. Write factory C only, flush and verify twice as `uninstall-C-read1.img` and `uninstall-C-read2.img`. Record a checkpoint and power-cycle without the stick to verify new B plus factory C falls into factory. Re-enter the reviewed RAM route, re-verify the mixed pair, write factory B only, flush and verify twice as `uninstall-B-read1.img` and `uninstall-B-read2.img`. Verify the final factory pair and run the same factory boot check. Preserve all five other NAND partitions and keep stick saves and both verified backups.

The only approved persistent NAND targets in this proposed procedure are `nandb` and `nandc`. Boot checks may cause normal stock OS writes to its mutable partitions. Those are observed separately from installer writes. If the tested installer cannot enforce a journaled stop after C, no deliberate mixed-state power cycle is permitted.

## Exact partition images for the approval

Use the original 20261116-164406 factory backup on the PC as the source for the factory restore. The full new read-only backup supplies the rollback bytes for the present R1b pair. Compare every target and opened-again readback against this table.

| Image | Destination if approved | SHA-256 |
| --- | --- | --- |
| Original factory B | /dev/nandb, factory restore after mixed checkpoint | 0ea0a7b96e79c1191e740d66d097ab4b5f6c0571f41b4e29f41a69af87a8ff0f |
| Original factory C | /dev/nandc, first factory restore write | 173845795aab12589c8c0b3c5249809487fc1026a7f113fcc005db5b70026ddd |
| Current R1b B | /dev/nandb, only if required for approved pre-test rollback | b5700e2924a09cf59dc1d46055523807b8aeefacc39df6ee205a9f7d9c08a6bf |
| Current R1b C | /dev/nandc, only if required for approved pre-test rollback | 01f2ab79bf7dac48c118de90b2cba62ffcc6aa81d61616a9d0c34fbfb355d877 |
| Production B | /dev/nandb, resume install after mixed checkpoint | b5700e2924a09cf59dc1d46055523807b8aeefacc39df6ee205a9f7d9c08a6bf |
| Production C | /dev/nandc, install checkpoint | ed73652c7c6e4172b053a124884aab533c125766bdc8de0736d6d7679f95ee8d |

Use the journaled installer's checkpoint action for the C-only install and resume for the B write. Capture backup, journal and readback files on the designated session stick and archive them on the PC. Keep installer, restore and rollback activity to the named B/C partitions. If rollback is required, verify the exact source pair for the applicable checkpoint before reopening any target.

Maintenance progress counts bytes across copies, hashes and verification reads. The estimate uses the same per-action byte budget at a provisional 2 MiB/s, calibrated against the dump that was still running at 13 minutes. It stays under the current stage until a terminal screen. Read-only verification often finishes faster than that conservative rate. Uptime-stamped stage lines provide data for recalibration.

The chunked writer preserves the adapter's B/C-only device selection, block-device validation, exact input size check, and non-truncating writes. It advances the seek offset in 4 MiB chunks, then calls sync and flushes the target block buffers. Verification opens and hashes the full device twice, with a fresh block flush before each read. A failed chunk follows the same journal and rollback path as a failed write.

These changes apply to the maintenance RAM payload. The production C and embedded URAMDISK retain the hashes below. The bootstatus read directly from that URAMDISK is the original binary with SHA-256 `bb897ed25e6c1a07b5a179b3e01b32ce5a0d491c8f97f76ef6b171de92f94c00`.

## Held offline candidate

- NAND B SHA-256: b5700e2924a09cf59dc1d46055523807b8aeefacc39df6ee205a9f7d9c08a6bf
- NAND C SHA-256: ed73652c7c6e4172b053a124884aab533c125766bdc8de0736d6d7679f95ee8d
- Production URAMDISK SHA-256: 4840769d224d345d9dab18137f2ea5b926ec1dbfb390686ad3f6aff311265c65
- Kit persistent UIMAGE SHA-256: 13286c3651b26ea2baad885ad7e6f56d748f117e8bb4aeee35556256c3f3dc60

See [kernel lineage and offline evidence](KERNEL-LINEAGE.md) and the [compact candidate qualification](R1B-KERNEL-DEPENDENCIES.md#stick-module-and-compact-candidate). Before a write, review how the RAM launcher mounts proc, sysfs and the designated stick and calls the installer with its job path and checkpoint action. The replay image itself expects those explicit arguments. The restore, read-only dump and uninstall routes are separate operator steps and have not been qualified on hardware.

The production XZ ramdisk retains the normal factory fallback. NANDC retains the factory 4 MiB FAT boot sector. fsck passed with 1971/2036 clusters. U-Boot sandbox read 3,609,392 kernel bytes (CRC32 3968f19a) and 425,200 ramdisk bytes (CRC32 bf5970df). All 14 installer ARM replay cases passed on file-backed partitions. The maintenance replay separately exercises the stick job flow on seven disposable file-backed NAND nodes. Readback receipts contain two fresh hashes per verified partition, with a block flush before each cabinet read. The cabinet dump, block writes and mixed boots require their separate hardware checkpoints.
