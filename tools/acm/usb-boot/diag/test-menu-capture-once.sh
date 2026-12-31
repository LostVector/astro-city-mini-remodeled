#!/bin/sh
# Runs inside acm-vf2-armv7: exercise kit-dural-once under ARM BusyBox with
# stubbed USB write, pidof and framebuffer paths.
set -eu
R=/tmp/kit-stick-final-root
T=/tmp/menu-capture-test; rm -rf $T; mkdir -p $T/rt $T/stick/vf2/diag $T/bin $T/sys
cp /src/menu-capture-once $T/rt/
cat > $T/rt/overlay-games.sh <<'S'
overlay_usb_write() { op=$1; shift; echo "USB_WRITE $op: $*" >>"$TEST_LOG"; "$@"; }
S
head -c 3072000 /dev/urandom > $T/fb0
for f in virtual_size:480,1600 stride:1920 bits_per_pixel:32 mode:U:480x800p-60 rotate:0; do echo "${f#*:}" > $T/sys/${f%%:*}; done
# Patch device paths for the sandbox only.
sed -e "s#/dev/fb0#$T/fb0#g" -e "s#/sys/class/graphics/fb0#$T/sys#g" -e "s#/tmp/vf2-menu#$T/vf2-menu#g" $T/rt/kit-dural-once > $T/rt/k
cat > $T/bin/pidof <<'S'
#!/bin/sh
[ -e "$TEST_MENU" ] && echo 1234 || exit 1
S
chmod +x $T/bin/pidof
# Speed up: scale sleeps down.
sed -i -e 's/for at in 12 20 30 45/for at in 1 2 3 4/' -e 's/-ge 120/-ge 5/' $T/rt/k
export TEST_LOG=$T/log TEST_MENU=$T/menu-up ACM_OVERLAY_RUNTIME=$T/rt ACM_DIAG_STICK=$T/stick
export PATH=$T/bin:$PATH
start=$(date +%s)
qemu-arm -L $R $R/bin/busybox sh $T/rt/k; rc=$?
echo "returned rc=$rc after $(( $(date +%s) - start ))s (must be immediate)"
sleep 1; touch $TEST_MENU     # menu appears 1 s later
sleep 4; rm -f $TEST_MENU     # leave menu (game launch) before capture 4
sleep 3
cat $TEST_LOG; ls -la $T/stick/vf2/diag; cat $T/stick/vf2/diag/vf2-menu-capture-1.txt
cmp $T/fb0 $T/stick/vf2/diag/vf2-menu-capture-1.fb && echo "fb copy identical"
ls $T/vf2-menu* 2>/dev/null && echo "LEFTOVER TMP" || echo "tmp cleaned"
# No stick diag dir -> no-op
rm -rf $T/stick/vf2/diag; qemu-arm -L $R $R/bin/busybox sh $T/rt/k; echo "no-diag rc=$?"; sleep 2; ls $T/stick/vf2
