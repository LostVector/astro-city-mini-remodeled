# Windows owner build

Setup checks owner ROM archives before offering the game build. The Windows bootstrap cold-boots each model for 120 frames and checks the complete uploaded program against its release digest. Setup generates the AOT source in a private PC directory. It extracts the two pinned linker libraries from the owner’s nandd.img and checks their hashes. The reviewed ACM-CFW kit does not contain nandd.img.

The Windows toolchain uses Debian GCC 12.2.0-14 and binutils 2.40-2 sources. The target objects and ABI come from the pinned Debian ARM hard-float cross packages. The MinGW BFD build uses 64-bit bucket arithmetic to match Debian. VF2 uses the Debian order for six Cortex-A8 workaround veneers from non-TGP source sections and reuses the original ELF build-ID note. The stage and cache gates verify the complete output SHA-256. The build-ID note alone does not establish identity.

Run the Canadian cross from this directory with Dockerfile.owner-toolchain. The result is in /build/windows-arm in the builder. Record the exact Debian package versions and retain the full build output when qualifying a build. Run build-windows-tgp-bootstrap.sh in the same MinGW-capable builder with the pinned GCC zlib directory and a fresh output directory. Run freeze-owner-link-inputs.py with the two archived release trees and their recorded link logs to create owner-build. Its output excludes the ROM-derived AOT objects and the two stock linker libraries. Add the toolchain and title bootstrap executables to the structure checked by wizard_preflight.py. Keep generated objects, owner ROMs, firmware backups and final locally built games outside the public bundle and Git.

The Windows build has been tested with a short Setup directory. Windows legacy path handling can fail when a deeply nested destination exceeds the filesystem paths supported by GCC or ZIP extraction.

## Corresponding source

Run fetch-compiler-sources.py --corresponding in a fresh source distribution directory. It fetches and checks the exact Debian GCC, binutils, ARM sysroot and MinGW source packages. Include the extracted GCC and binutils license notices, GCC Runtime Library Exception 3.1, glibc notices, Linux UAPI notices, compiler prerequisites, and this directory’s build and normalization scripts. Preserve libstdc++ and libgcc runtime notices and each component’s applicable license. Keep the compiler prerequisites downloaded and checked by GCC’s download_prerequisites script alongside the Debian source archives.

The frozen wizard also uses the AGPL-3.0-or-later dissect.extfs reader, plus Apache-2.0 dissect.cstruct and dissect.util. Include those pinned sources and notices and the matching wizard source with a public distribution. The clean-PC wizard additionally bundles a reproducible libwdi v1.5.1 helper. Its complete upstream source archive, tracked inbox-WinUSB patch, build recipe and LGPL/GPL texts ship beside the executable. The package recipe verifies the driver binary and source archive hashes. The patch uses the Windows inbox WinUSB service with no vendor coinstaller files. It keeps libwdi's catalog generation and certificate signing. See [libwdi source](https://github.com/pbatard/libwdi/tree/9b23b82a2dd1cbffc16d46c212f92c6bf8c0c602) and [Microsoft's inbox WinUSB INF instructions](https://learn.microsoft.com/en-us/windows-hardware/drivers/usbcon/winusb-installation).

## Clean-checkout release gate

Use all four linker copies emitted by the normalized Canadian cross build. Install the same qualified ld executable as both ld.exe and ld.bfd.exe in the target bin directory and both target-prefixed names in the top-level bin directory. A partially refreshed toolchain can select the old linker through GCC's target search path.

From a clean clone, run qualify-owner-games.py with the extracted Setup directory, the owner's verified factory archive, vf2.zip and daytona.zip, in that order. The script checks all four linker hashes, uses the selected archive for both pinned libraries, and builds both games in a fresh temporary directory before checking their full hashes. Run this gate against the staged distribution before packaging.
