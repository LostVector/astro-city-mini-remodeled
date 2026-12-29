#!/bin/sh
# Build the Windows x64 driver helper from pinned LGPL source.
set -eu
[ "$#" -eq 2 ] || { echo "Usage: $0 <libwdi checkout> <new output dir>" >&2; exit 2; }
base=$(cd "$(dirname "$0")" && pwd)
source=$(cd "$1" && pwd)
revision=9b23b82a2dd1cbffc16d46c212f92c6bf8c0c602
git -C "$source" cat-file -e "$revision^{commit}"
mkdir "$2"
out=$(cd "$2" && pwd)
temp=$(mktemp -d)
trap 'rm -rf "$temp"' EXIT
git -C "$source" archive --format=tar.gz --prefix=libwdi/ "$revision" >"$out/libwdi-v1.5.1.tar.gz"
tar -xf "$out/libwdi-v1.5.1.tar.gz" -C "$temp"
cd "$temp/libwdi"
sed -i 's/\r$//' libwdi/winusb.cat.in libwdi/winusb.inf.in
patch -p1 <"$base/libwdi-inbox-winusb.patch"
cp COPYING COPYING-LGPL "$out/"
cp "$base/libwdi-inbox-winusb.patch" "$base/build-libwdi.sh" "$out/"
export SOURCE_DATE_EPOCH=1798416000
export TZ=UTC
export LDFLAGS=-Wl,--no-insert-timestamp
autoreconf -fi
./configure --host=x86_64-w64-mingw32 --disable-32bit --disable-debug --disable-shared --enable-static --enable-examples-build
find libwdi -name '*.in' -type f -exec touch -d "@$SOURCE_DATE_EPOCH" {} +
make -C libwdi installer_x64.exe
touch -d "@$SOURCE_DATE_EPOCH" libwdi/installer_x64.exe
make -C libwdi
make -C examples wdi-simple.exe
x86_64-w64-mingw32-strip -o "$out/wdi-simple.exe" examples/wdi-simple.exe
sha256sum "$out/wdi-simple.exe"
