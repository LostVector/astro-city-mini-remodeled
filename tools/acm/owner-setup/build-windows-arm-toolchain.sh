#!/bin/bash
# Run in an amd64 Debian Bookworm builder, never on the owner PC.
set -euo pipefail
here=$(cd "$(dirname "$0")" && pwd)
work=$(realpath -m "${1:?toolchain work directory required}")
jobs=${JOBS:-8}
host=x86_64-w64-mingw32
target=arm-linux-gnueabihf
prefix=$work/windows-arm
export LC_ALL=C SOURCE_DATE_EPOCH=1672531200
mkdir -p "$work/sources" "$work/binutils-build" "$work/gcc-build" "$prefix/sysroot/usr"
cd "$work/sources"
python3 "$here/fetch-compiler-sources.py"
gcc=$PWD/gcc-12_12.2.0-14
binutils=$PWD/binutils_2.40-2
make -C "$gcc" -f debian/rules patch DEB_TARGET_ARCH=armhf
python3 "$here/normalize-bfd-host-width.py" "$binutils"
cd "$gcc/src"
if [ ! -e gmp ] || [ ! -e mpfr ] || [ ! -e mpc ] || [ ! -e isl ]; then
    sed 's@http://gcc.gnu.org/pub/gcc/infrastructure/@https://gcc.gnu.org/pub/gcc/infrastructure/@' \
        contrib/download_prerequisites > "$work/download-prerequisites"
    sh "$work/download-prerequisites"
fi

# Reuse the exact Debian ARM target headers, startup files and static libraries.
# MinGW is only the host for the compiler executables.
cp -a "/usr/$target" "$prefix/"
cp -a "/usr/$target" "$prefix/sysroot/usr/"
cp -a "/usr/$target/include" "$prefix/sysroot/usr/include"
# The Windows linker resolves these script inputs using its bundled library
# search path. Preserve the same glibc files and GROUP order.
for script in "$prefix/$target/lib/libc.so" "$prefix/sysroot/usr/$target/lib/libc.so"; do
    sed -i "s@/usr/$target/lib/@@g" "$script"
done
mkdir -p "$prefix/lib/gcc/$target" "$prefix/lib/gcc-cross/$target"
cp -a "/usr/lib/gcc-cross/$target/12" "$prefix/lib/gcc/$target/"
cp -a "/usr/lib/gcc-cross/$target/12" "$prefix/lib/gcc-cross/$target/"
for compiler_dir in "$prefix/lib/gcc/$target/12" "$prefix/lib/gcc-cross/$target/12"; do
    rm -f "$compiler_dir/cc1" "$compiler_dir/cc1plus" "$compiler_dir/collect2" \
        "$compiler_dir/lto1" "$compiler_dir/lto-wrapper" "$compiler_dir/liblto_plugin.so"
done

export CC=$host-gcc-posix CXX=$host-g++-posix LDFLAGS=-static
cd "$work/binutils-build"
"$binutils/configure" --build=x86_64-linux-gnu --host="$host" --target="$target" \
    --prefix="$prefix" --with-sysroot="$prefix/sysroot" --disable-nls --disable-werror \
    --disable-gdb --disable-gprofng --disable-gold --disable-shared \
    --enable-deterministic-archives --enable-plugins --with-pkgversion='GNU Binutils for Debian'
make -j"$jobs" all-binutils all-gas all-ld
make install-binutils install-gas install-ld
cd "$work/gcc-build"
"$gcc/src/configure" --build=x86_64-linux-gnu --host="$host" --target="$target" \
    --prefix="$prefix" --with-sysroot="$prefix/sysroot" \
    --with-build-time-tools="/usr/$target/bin" --with-pkgversion='Debian 12.2.0-14' \
    --with-bugurl=file:///usr/share/doc/gcc-12/README.Bugs --enable-languages=c,c++ \
    --with-gcc-major-version-only --enable-linker-build-id --without-included-gettext \
    --enable-threads=posix --disable-nls --enable-clocale=gnu --enable-gnu-unique-object \
    --enable-libstdcxx-time=yes --with-default-libstdcxx-abi=new \
    --disable-libitm --disable-libquadmath --disable-libquadmath-support \
    --enable-default-pie --enable-multiarch --disable-sjlj-exceptions \
    --with-arch=armv7-a+fp --with-float=hard --with-mode=thumb --disable-werror \
    --enable-checking=release --disable-bootstrap --disable-multilib
make -j"$jobs" all-gcc
make install-gcc
find "$prefix" -xtype l -delete
find "$prefix" -type f -name '*.exe' -print0 | xargs -0 -r -n 1 "$host-strip" --strip-debug
file "$prefix/bin/$target-g++.exe" "$prefix/bin/$target-ld.exe"
