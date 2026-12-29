#!/bin/sh
# Compile the open support programs without game or firmware inputs.
set -eu
[ "$#" -eq 1 ] || { echo "Usage: $0 <new output directory>" >&2; exit 2; }
here=$(cd "$(dirname "$0")" && pwd)
cc=${CC:-arm-linux-gnueabihf-gcc}
mkdir "$1"
out=$(cd "$1" && pwd)
cd "$here/../usb-boot"
"$cc" -O2 -static evlog.c -o "$out/evlog"
"$cc" -O2 -static mqreset.c -o "$out/vf2-mqreset"
"$cc" -O2 -static -mcpu=cortex-a7 switchroot.c -o "$out/switchroot"
"$cc" -O2 -static -mcpu=cortex-a7 -I"$here/../../../third_party/stb" compose-icon.c -o "$out/compose-icon"
cd "$here/../vf2-candidate"
"$cc" -O2 -static -Wall -Wextra -Werror clock-watch.c -o "$out/clock-watch"
# The boot fallback predates the runtime logger's -p option.
scratch=$(mktemp -d)
trap 'rm -rf "$scratch"' EXIT
git -C "$here" show 38daf8a:tools/acm/usb-boot/evlog.c >"$scratch/evlog.c"
"$cc" -O2 -static -mcpu=cortex-a7 "$scratch/evlog.c" -o "$out/evlog-squashfs"
cd "$out"
sha256sum clock-watch compose-icon evlog evlog-squashfs switchroot vf2-mqreset
