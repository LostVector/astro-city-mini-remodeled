#!/bin/sh
# Stage the accepted Debian armhf libraries and their corresponding source.
set -eu
[ "$#" -eq 2 ] || { echo "Usage: $0 <new staging directory> <corresponding source dir>" >&2; exit 2; }
here=$(cd "$(dirname "$0")" && pwd)
runtime=/usr/arm-linux-gnueabihf/lib
sources=$(cd "$2" && pwd)
for pin in libc6-armhf-cross:2.36-8cross1 libgcc-s1-armhf-cross:12.2.0-14cross1 libatomic1-armhf-cross:12.2.0-14cross1; do
    [ "$(dpkg-query -W -f='${Version}' "${pin%:*}")" = "${pin#*:}" ] ||
        { echo "Unexpected Debian package version for ${pin%:*}" >&2; exit 1; }
done
manifest=$(mktemp)
trap 'rm -f "$manifest"' EXIT
pins=$here/../ACCEPTED-RELEASE.md
[ -f "$pins" ] || pins=$here/ACCEPTED-RELEASE.md
awk '/^[a-f0-9]+  vf2\/runtime\/(ld-linux-armhf.so\.3|lib(c|m|pthread|rt|dl).so\.[0126]|lib(gcc_s|atomic).so\.1)$/ { sub("vf2/runtime/",""); print }'     "$pins" >"$manifest"
[ "$(wc -l <"$manifest")" -eq 8 ]
(cd "$runtime" && sha256sum -c "$manifest")
mkdir "$1"
out=$(cd "$1" && pwd)
mkdir -p "$out/vf2/runtime" "$out/licenses/debian-armhf"
while read -r hash name; do
    install -m 0644 "$runtime/$name" "$out/vf2/runtime/$name"
done <"$manifest"
(cd "$out/vf2/runtime" && sha256sum -c "$manifest")
for package in libc6-armhf-cross libgcc-s1-armhf-cross libatomic1-armhf-cross; do
    cp -L "/usr/share/doc/$package/copyright" "$out/licenses/debian-armhf/$package.copyright"
done
# These source archives are downloaded and checksum-verified by fetch-compiler-sources.py --corresponding.
for name in glibc_2.36-8.dsc glibc_2.36-8.debian.tar.xz glibc_2.36.orig.tar.xz     gcc-12_12.2.0-14.dsc gcc-12_12.2.0-14.debian.tar.xz gcc-12_12.2.0.orig.tar.gz     gcc-12-cross_15.dsc gcc-12-cross_15.tar.xz cross-toolchain-base_66.dsc cross-toolchain-base_66.tar.xz; do
    cp "$sources/$name" "$out/licenses/debian-armhf/"
done
cp "$here/stage-debian-runtime.sh" "$here/fetch-compiler-sources.py" "$out/licenses/debian-armhf/"
cp "$pins" "$out/licenses/debian-armhf/"
