#!/bin/sh
# Repack the prior accepted owner-local boot image with the source-built icon helper.
set -eu
[ "$#" -eq 3 ] || { echo "Usage: $0 <prior owner boot image> <built helpers directory> <new boot image>" >&2; exit 2; }
old=$1
helpers=$2
out=$3
[ ! -e "$out" ]
printf '%s  %s\n' 8376c7674da6294573d484831efbcf3837729dafee368d67c620f4a831b01e32 "$old" |
    sha256sum -c -
scratch=$(mktemp -d)
trap 'rm -rf "$scratch"' EXIT
unsquashfs -d "$scratch/root" "$old"
install -m 0755 "$helpers/compose-icon" "$scratch/root/opt/vf2/compose-icon"
cmp "$helpers/evlog-squashfs" "$scratch/root/opt/vf2/evlog"
mksquashfs "$scratch/root" "$scratch/boot" -noappend -comp xz -b 131072     -all-root -all-time 0 -mkfs-time 0 -processors 1
printf '%s  %s\n' 3b34b544ba1695aa69c47b84974788583e72f177759680c31d5b81bec2c1c5ec "$scratch/boot" |
    sha256sum -c -
mv "$scratch/boot" "$out"
