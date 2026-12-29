# Astro City Mini Setup

This alpha modifies the original Astro City Mini’s internal firmware. Use it at your own risk. Keep the verified factory backup so you can restore the Mini.

## What you need

- Use Windows 10 or 11 on an x64 PC. Extract the whole Setup package. Keep its subfolders beside AstroCityMiniSetup.exe.
- Use a removable USB stick of 2 GB or more and a Mini USB data cable. Fresh Setup erases the selected stick and uses up to 8 GiB. Updates preserve saves and existing menu art.
- Keep the official acm-install_20221203.zip beside Setup. Get it from the [ACM-CFW alpha 0.1 release](https://github.com/acm-cfw/acm-cfw.github.io/releases/tag/acm-alpha-v0.1).
- Provide your own dumps for the MAME 0.289 parent sets vf2 (Version 2.1) and daytona (Revision A). Add model1io.zip unless Daytona already includes epr-14869c.25. Other releases work when the files match.

Windows SmartScreen may warn about the unsigned Setup executable. Verify the download source and compare the executable’s SHA-256 with the release note. Leave Windows protection enabled. [Microsoft guidance](https://support.microsoft.com/en-us/windows/security/windows-security/app-browser-control-in-the-windows-security-app)

## Install

1. **Preflight.** Resolve any missing kit or ROM entries. Leave the ZIPs zipped beside Setup and select **Check again**.
2. **Choose your USB stick.** Confirm its drive letter and model before Setup prepares it.
3. **Connect the Mini.** Keep the Mini unplugged if Setup offers the one-time USB driver install. Approve the administrator prompt, then wait for Setup to say it is listening. When Setup is listening, move the stick from the PC to the Mini’s 2P port. With the Mini’s switch ON, connect its USB data cable to the PC. If it is already connected, reconnect it.
4. **Install.** Keep both connected while the Mini shows progress. At **DONE - UNPLUG**, unplug the Mini’s cable, then move the stick from 2P back to the PC.
5. **Factory backup.** Setup verifies the backup and saves it beside the executable. Keep a second copy of that folder.
6. **Setup complete.** Move the stick to 2P and plug in the Mini’s cable to play. Start the Mini without the stick for the stock menu.

## Troubleshooting and restore

- If preflight reports the missing Daytona I/O ROM, add model1io.zip from the same romset and select **Check again**.
- If the Mini never connects, confirm it is using a data-capable cable and follow **Reconnect**. If it still fails, keep the connection receipt. If Setup offers **Install the USB driver**, keep the Mini unplugged while Windows stages it. If binding fails, keep the connection receipt.
- If Setup says **Unsupported factory firmware**, select **Open firmware fingerprint** and share only the generated text file. Keep your raw NAND backup, ROMs, and saves private.
- If the Mini shows installation progress, keep its cable and stick connected until the job finishes.
- To restore factory firmware, put the original installation stick at the PC, select **Restore factory**, and select your own verified factory backup. Follow the connection instructions. After completion, leave the stick at the PC and plug in the Mini to start the stock menu.
- If the Mini will not boot, preserve the stick and factory backup. Unplug its cable, remove the stick, and plug the cable back in to try a stock boot. If that fails, keep the receipts and request FEL recovery guidance before making further firmware changes.

## Larger sticks

The 64 GB and 128 GB fixtures passed the mocked Windows format flow and sparse-disk FAT32 staging and readback. A hardware check still needs disposable sticks of both sizes, Windows format and re-enumeration, verified staging, a Mini mount during installation, and stock and enhanced boot checks.
