#!/bin/sh
set -eu
diagnostic=
if [ "${1:-}" = --diag ]; then
    diagnostic=-DBOOTSTATUS_DIAG
    shift
fi
if [ "${1:-}" = --maint ]; then
    diagnostic=-DBOOTSTATUS_MAINT
    shift
fi
if [ "${1:-}" = --owner ]; then
    diagnostic=-DBOOTSTATUS_OWNER
    shift
fi
[ "$#" -eq 1 ] || { echo "Usage: $0 [--diag|--maint|--owner] <output-directory>" >&2; exit 2; }
source=$(cd "$(dirname "$0")" && pwd)
mkdir -p "$1"
out=$(cd "$1" && pwd)
if [ "$diagnostic" = -DBOOTSTATUS_MAINT ]; then
    python3 "$source/extract-strip.py" "$source/Inter.ttf" "$out/strip-data.h" --maintenance "$out/maint-data.h"
elif [ "$diagnostic" = -DBOOTSTATUS_OWNER ]; then
    python3 "$source/extract-strip.py" "$source/Inter.ttf" "$out/strip-data.h" --owner
else
    python3 "$source/extract-strip.py" "$source/Inter.ttf" "$out/strip-data.h"
fi
"${CC:-arm-linux-gnueabihf-gcc}" -Os -marm -march=armv7ve -mfpu=neon-vfpv4 \
    -mtune=cortex-a7 -ffunction-sections -fdata-sections -static -nostdlib \
    -ffreestanding -Wl,--build-id=none ${diagnostic:+"$diagnostic"} \
    -I"$out" -I"$source/../release/r1b" "$source/bootstatus.c" -o "$out/bootstatus"
sha256sum "$out/bootstatus"
