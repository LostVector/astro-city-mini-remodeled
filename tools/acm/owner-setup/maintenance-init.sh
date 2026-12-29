#!/bin/busybox sh
# Isolated RAM boot, with the session FAT volume as its sole writable mount.
export PATH=/bin
bb() { /bin/busybox "$@"; }
state=/bootstatus.state
halt_screen() {
    bb sync
    if [ -n "${mounted:-}" ] && ! bb umount /boot; then set -- 18; fi
    if [ "$1" -eq 0 ]; then
        if [ "${started_job:-}" = owner-backup ]; then
            printf 'maint-backup-done 120\n' >"$state"
        else
            printf 'maint-done 120\n' >"$state"
        fi
    else
        fill=0
        read -r _ fill <"$state" || fill=0
        printf 'err-%02d %s\n' "$1" "$fill" >"$state"
    fi
    while :; do bb sleep 3600; done
}
bb mkdir -p /proc /sys /dev /boot
bb mount -t proc -o nodev,noexec,nosuid proc /proc || halt_screen 16
bb mount -t sysfs -o nodev,noexec,nosuid sysfs /sys || halt_screen 16
bb awk '$2=="/dev" && $3=="devtmpfs" {found=1} END {exit !found}' /proc/mounts ||
    bb mount -t devtmpfs -o nosuid devtmpfs /dev || halt_screen 16
disp=/sys/class/disp/disp/attr
{ echo 0 >"$disp/lcd_para"; echo 1 >/sys/class/lcd/reload_lcd_panel_func
  echo 0 >"$disp/lcd"; echo 1 >"$disp/lcd"; } 2>/dev/null
printf 'disk 0\n' >"$state"
/bootstatus "$state" --maintenance &
case " $(bb cat /proc/cmdline) " in
    *" root=/dev/sda1 "*) halt_screen 16 ;;
    *" partitions=boot-res@nanda:env@nandb:boot@nandc:rootfs@nandd:savedata@nande:misc@nandf:UDISK@nandg "*) ;;
    *) halt_screen 16 ;;
esac
attempts=0
until [ -b /dev/sda1 ]; do
    [ "$attempts" -lt 35 ] || halt_screen 17
    attempts=$((attempts + 1))
    bb sleep 1
done
bb mount -t vfat -o ro,nodev,noexec,nosuid /dev/sda1 /boot || halt_screen 17
mounted=1
maint=/boot/vf2/maint
install=/boot/owner-setup/kit-production
[ -d "$maint" ] && [ -d "$install" ] && [ -f "$maint/job" ] || halt_screen 17
bb mount -o remount,rw,nodev,noexec,nosuid /dev/sda1 /boot || halt_screen 17
if [ -f /center-owner-c-transition ]; then
    # This pinned RAM delivery stages recovery files before selecting the job.
    centered=$maint/owner-centered
    [ ! -L "$centered" ] && bb mkdir -p "$centered" || halt_screen 18
    for name in nandc.img before-nandc.img owner-c-transition; do
        target=$centered/$name
        bb cp "/center-$name" "$target.setup-new" &&
            bb cmp "/center-$name" "$target.setup-new" &&
            bb mv -f "$target.setup-new" "$target" || halt_screen 18
    done
    bb cp /center-allowed-pairs "$install/allowed-pairs.setup-new" &&
        bb cmp /center-allowed-pairs "$install/allowed-pairs.setup-new" &&
        bb mv -f "$install/allowed-pairs.setup-new" "$install/allowed-pairs" &&
        bb sync || halt_screen 18
    export ACM_MAINT_ACTION=owner-center-C
fi
started_job=$(bb cat "$maint/job")
ACM_INSTALL_BACKEND=cabinet ACM_INSTALL_APPROVED=1 \
    bb sh /maintenance-job.sh /dev "$maint" "$install"
halt_screen "$?"
