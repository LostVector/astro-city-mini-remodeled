# Device operations shared by the installer and file-backed replay.
# Source after defining bb() and setting images and job.

adapter_path() {
    case "$1" in nanda|nandb|nandc|nandd|nande|nandf|nandg) ;; *) return 1 ;; esac
    if [ "$adapter_mode" = cabinet ]; then
        printf '/dev/%s\n' "$1"
    else
        printf '%s/%s.img\n' "$images" "$1"
    fi
}

adapter_check() {
    local path=$1
    [ ! -L "$path" ] || return 1
    if [ "$adapter_mode" = cabinet ]; then [ -b "$path" ]; else [ -f "$path" ]; fi
}

adapter_init() {
    adapter_mode=${ACM_INSTALL_BACKEND:-fixture}
    case "$adapter_mode" in
        fixture) return 0 ;;
        cabinet)
            [ "$images" = /dev ] && [ "${ACM_INSTALL_APPROVED:-}" = 1 ] || return 1
            [ -z "${ACM_FIXTURE_QEMU:-}${ACM_FIXTURE_BUSYBOX:-}" ] || return 1
            job=$(cd "$job" && pwd -P) || return 1
            case "$job" in /boot/owner-setup/*) ;; *) return 1 ;; esac
            bb awk '$1=="/dev/sda1" && $2=="/boot" && $3=="vfat" && $4~/(^|,)rw(,|$)/ { ok=1 }
                    END {exit !ok}' /proc/mounts || return 1
            # Check kernel device identities, independent of mounted path aliases.
            local name identity
            for name in nanda nandb nandc nandd nande nandf nandg; do
                IFS= read -r identity <"/sys/class/block/$name/dev" || return 1
                case "$identity" in *:*) ;; *) return 1 ;; esac
                bb awk -v dev="$identity" '$3==dev { found=1 } END { exit found }'                     /proc/self/mountinfo || return 1
            done
            ;;
        *) return 1 ;;
    esac
}

adapter_size() {
    local path=$1
    adapter_check "$path" || return 1
    if [ "$adapter_mode" = cabinet ]; then
        bb blockdev --getsize64 "$path"
    else
        bb wc -c <"$path"
    fi
}

adapter_flush() {
    local path=$1
    if [ "$adapter_mode" = cabinet ] && [ -b "$path" ]; then
        bb blockdev --flushbufs "$path"
    fi
}

adapter_backup() {
    local path=$1 destination=$2
    adapter_check "$path" && adapter_flush "$path" || return 1
    if [ -n "${ACM_MAINT_PROGRESS:-}" ]; then
        (set -C; : >"$destination") && progress_stream "$path" "$destination"
    else
        bb dd "if=$path" "of=$destination" bs=1048576
    fi
}

adapter_write() {
    local name=$1 source=$2 path
    [ "${ACM_INSTALL_READONLY:-0}" != 1 ] || return 1
    case "$name" in nandb|nandc) ;; *) return 1 ;; esac
    path=$(adapter_path "$name") || return 1
    adapter_check "$path" && [ -f "$source" ] && [ ! -L "$source" ] &&
        [ "$(adapter_size "$path")" = "$(bb wc -c <"$source")" ] || return 1
    if [ -n "${ACM_MAINT_PROGRESS:-}" ]; then
        progress_stream "$source" "$path" || return 1
    else
        bb dd "if=$source" "of=$path" bs=1048576 conv=notrunc &&
            : || return 1
    fi
    bb sync && adapter_flush "$path"
}
