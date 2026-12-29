#!/bin/bash
set -euo pipefail
repo=$(cd "$(dirname "$0")/../../.." && pwd)
zlib=$(realpath "${1:?path to the zlib directory from the patched GCC source}")
output=$(realpath -m "${2:?output directory required}")
mkdir -p "$output"
make -C "$zlib" -f win32/Makefile.gcc PREFIX=x86_64-w64-mingw32- libz.a -j"${JOBS:-8}"
cd "$repo"
for title in vf2 daytona; do
    extra=()
    if [ "$title" = daytona ]; then extra=(MODEL2_ORIGINAL=1); fi
    make -j"${JOBS:-8}" -f Makefile -f tools/acm/owner-setup/owner-tgp-bootstrap.mk \
        CXX=x86_64-w64-mingw32-g++-posix OBJ="$output/$title/obj" BIN="$output/$title" \
        CXXFLAGS="-std=c++20 -O2 -DNDEBUG -ffp-contract=off -Isrc -Isrc/core/shim_include -I$zlib" \
        LDLIBS="$zlib/libz.a -static -Wl,--stack,16777216" "${extra[@]}" "$output/$title/owner-tgp-bootstrap.exe"
done
