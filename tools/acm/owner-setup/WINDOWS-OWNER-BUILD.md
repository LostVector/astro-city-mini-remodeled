# Windows owner build

Setup checks owner ROM archives before offering the game build. The Windows bootstrap cold-boots each model for 120 frames and checks the complete uploaded program against its release digest. Setup generates the AOT source in a private PC directory. It extracts the two pinned linker libraries from the owner’s nandd.img and checks their hashes. The reviewed ACM-CFW kit does not contain nandd.img.

The Windows toolchain uses Debian GCC 12.2.0-14 and binutils 2.40-2 sources. The target objects and ABI come from the pinned Debian ARM hard-float cross packages. The MinGW BFD build uses 64-bit bucket arithmetic to match Debian. VF2 uses the Debian order for six Cortex-A8 workaround veneers from non-TGP source sections and reuses the original ELF build-ID note. The stage and cache gates verify the complete output SHA-256. The build-ID note alone does not establish identity.

Run the Canadian cross from this directory with Dockerfile.owner-toolchain. The result is in /build/windows-arm in the builder. Record the exact Debian package versions and retain the full build output when qualifying a build. Run build-windows-tgp-bootstrap.sh in the same MinGW-capable builder with the pinned GCC zlib directory and a fresh output directory. Run freeze-owner-link-inputs.py with the two archived release trees and their recorded link logs to create owner-build. Its output excludes the ROM-derived AOT objects and the two stock linker libraries. Add the toolchain and title bootstrap executables to the structure checked by wizard_preflight.py. Keep generated objects, owner ROMs, firmware backups and final locally built games outside the public bundle and Git.

The Windows build has been tested with a short Setup directory. Windows legacy path handling can fail when a deeply nested destination exceeds the filesystem paths supported by GCC or ZIP extraction.

## Corresponding source

Run fetch-compiler-sources.py --corresponding in a fresh source distribution directory. It fetches and checks the exact Debian GCC, binutils, ARM sysroot and MinGW source packages. Include the extracted GCC and binutils license notices, GCC Runtime Library Exception 3.1, glibc notices, Linux UAPI notices, compiler prerequisites, and this directory’s build and normalization scripts. Preserve libstdc++ and libgcc runtime notices and each component’s applicable license. Keep the compiler prerequisites downloaded and checked by GCC’s download_prerequisites script alongside the Debian source archives.

The frozen wizard also uses the AGPL-3.0-or-later dissect.extfs reader, plus Apache-2.0 dissect.cstruct and dissect.util. Include those pinned sources and notices and the matching wizard source with a public distribution. The owner-build candidate has no libwdi binary. Include the corresponding libwdi source and its LGPL notice if the driver binding feature is packaged later.
