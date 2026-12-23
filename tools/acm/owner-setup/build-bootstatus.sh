#!/bin/sh
set -eu
[ "$#" -eq 1 ] || { echo "Usage: $0 <output-directory>" >&2; exit 2; }
source=$(cd "$(dirname "$0")" && pwd)
mkdir -p "$1"
out=$(cd "$1" && pwd)
python3 "$source/extract-strip.py" "$source/Inter.ttf" "$out/strip-data.h"
"${CC:-arm-linux-gnueabihf-gcc}" -Os -marm -march=armv7ve -mfpu=neon-vfpv4 \
    -mtune=cortex-a7 -ffunction-sections -fdata-sections -static -nostdlib \
    -ffreestanding -Wl,--build-id=none -I"$out" "$source/bootstatus.c" -o "$out/bootstatus"
sha256sum "$out/bootstatus"
