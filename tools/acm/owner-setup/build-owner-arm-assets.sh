#!/bin/sh
set -eu
[ "$#" -eq 2 ] || { echo "Usage: $0 <Debian armhf busybox-static binary> <output-directory>" >&2; exit 2; }
source=$(cd "$(dirname "$0")" && pwd)
toolbox=$1
mkdir -p "$2"
out=$(cd "$2" && pwd)
printf '%s  %s\n' 9b89dbebc390b4b9174a449df18b422892387bf35717a63cf1e0aef5b4e8dcfe "$toolbox" | sha256sum -c -
cp "$toolbox" "$out/busybox"
build=$(mktemp -d)
trap 'rm -rf "$build"' EXIT
sh "$source/build-bootstatus.sh" --baseline "$build/production"
sh "$source/build-bootstatus.sh" --maint "$build/maintenance"
sh "$source/build-bootstatus.sh" --owner "$build/owner"
cp "$build/production/bootstatus" "$out/bootstatus-production"
cp "$build/maintenance/bootstatus" "$out/bootstatus-maintenance"
cp "$build/owner/bootstatus" "$out/bootstatus-owner"
"${CC:-arm-linux-gnueabihf-gcc}" -Os -marm -march=armv7ve -mfpu=neon-vfpv4 -mtune=cortex-a7 \
    -static -nostdlib -ffreestanding -Wl,--build-id=none -s \
    "$source/../release/r1b/usb-poll-delay.c" -o "$out/usb-poll-delay"
