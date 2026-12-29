#!/bin/sh
set -eu
diagnostic=
if [ "${1:-}" = --baseline ]; then
    baseline=1
    shift
fi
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
[ "$#" -eq 1 ] || { echo "Usage: $0 [--baseline|--diag|--maint|--owner] <output-directory>" >&2; exit 2; }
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
input=$source/bootstatus.c
if [ "${baseline:-0}" = 1 ]; then
    # The first-install seed is already pinned. Build its reviewed source.
    archived=$(mktemp -d)
    trap 'rm -rf "$archived"' EXIT
    input=$archived/bootstatus.c
    git -C "$source" show 4d6be52:tools/acm/owner-setup/bootstatus.c >"$input"
fi
"${CC:-arm-linux-gnueabihf-gcc}" -Os -marm -march=armv7ve -mfpu=neon-vfpv4 \
    -mtune=cortex-a7 -ffunction-sections -fdata-sections -static -nostdlib \
    -ffreestanding -Wl,--build-id=none ${diagnostic:+"$diagnostic"} \
    -I"$out" -I"$source/../release/r1b" "$input" -o "$out/bootstatus"
sha256sum "$out/bootstatus"
