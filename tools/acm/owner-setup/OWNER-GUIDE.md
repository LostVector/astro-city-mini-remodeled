# Astro City Mini - Remodeled Setup

This alpha modifies the original Astro City Mini’s internal firmware. Use it at your own risk. Keep the verified factory backup so you can restore the Mini.

## What you need

- Use Windows 10 or 11 on an x64 PC. Extract the whole Setup package. Keep its subfolders beside AstroCityMiniSetup.exe.
- Use a removable USB stick of 2 GB or more and a Mini USB data cable. Fresh Setup erases the selected stick and uses up to 8 GiB. Updates preserve saves and existing menu art.
- Keep the official acm-install_20221203.zip beside Setup. Get it from the [ACM-CFW alpha 0.1 release](https://github.com/acm-cfw/acm-cfw.github.io/releases/tag/acm-alpha-v0.1).
- Provide your own dumps for the MAME 0.289 parent sets vf2 (Version 2.1) and daytona (Revision A). Add model1io.zip unless Daytona already includes epr-14869c.25. Other releases work when the files match.

Windows SmartScreen may warn about the unsigned Setup executable. Verify the download source and compare the executable’s SHA-256 with the release note. Leave Windows protection enabled. [Microsoft guidance](https://support.microsoft.com/en-us/windows/security/windows-security/app-browser-control-in-the-windows-security-app)

## Install

1. **Preflight.** Resolve missing kit or ROM entries. Leave the archives zipped beside Setup and select **Check again**.
2. **Back up your Mini.** If Setup finds no verified factory backup, keep the Mini unplugged and select the USB stick at the PC. Setup prepares the stick. When Setup is listening, move the stick to 2P and plug the Mini's power and data cable into the PC with the Mini switch ON. At **BACKUP DONE - UNPLUG**, unplug the Mini cable to turn it off. Move the stick back to the PC. Setup saves and verifies all seven factory NAND images. This session only reads NAND. Keep a second copy of the verified backup. Setup skips this session when it finds a verified backup beside itself.
3. **Prepare the install.** Leave the stick at the PC and the Mini unplugged. Setup builds the games, boot image, owner boot screen and menu art. Setup automatically reuses the stick that made the backup. If you started with an existing PC backup, select a stick when Setup asks.
4. **Connect for install.** Wait for Setup to say it is listening. Move the stick to 2P and connect the Mini's cable to the PC with its switch ON. If Setup offers the one-time USB driver install, wait for it to finish before connecting the Mini.
5. **Install.** Keep the cable at the PC and the stick in 2P while the Mini shows progress. Setup verifies that the live boot partitions match the backup before writing. At **DONE - UNPLUG**, unplug the Mini's cable, then move the stick back to the PC.
6. **Verify.** Leave the stick at the PC while Setup checks the install receipt.
7. **Play.** Put the stick in 2P and reconnect the Mini's cable to play. Start the Mini without the stick for the stock menu.

## Troubleshooting and restore

- If preflight reports the missing Daytona I/O ROM, add model1io.zip from the same romset and select **Check again**.
- If the Mini never connects, confirm it is using a data-capable cable and follow **Reconnect**. If it still fails, keep the connection receipt. If Setup offers **Install the USB driver**, keep the Mini unplugged while Windows stages it. If binding fails, keep the connection receipt.
- If Setup says **Unsupported factory firmware**, select **Open firmware fingerprint** and share only the generated text file. Keep your raw NAND backup, ROMs, and saves private.
- If the Mini shows installation progress, keep its cable and stick connected until the job finishes.
- To restore factory firmware, put the original installation stick at the PC, select **Restore factory**, and select your own verified factory backup. Follow the connection instructions. After completion, leave the stick at the PC and plug in the Mini to start the stock menu.
- If the Mini will not boot, preserve the stick and factory backup. Unplug its cable, remove the stick, and plug the cable back in to try a stock boot. If that fails, keep the receipts and request FEL recovery guidance before making further firmware changes.

## Larger sticks

Setup has been tested on real 2?32 GB sticks. Larger sticks are supported
and use an 8 GiB FAT32 partition. Please report any problems with larger
sticks. The real Windows formatter passed on attached 64 GiB and 128 GiB
virtual disks, with a 1 MiB partition offset and 4 KiB clusters.
