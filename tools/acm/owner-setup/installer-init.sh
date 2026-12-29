#!/bin/busybox sh
# Installer transaction. The default backend accepts only regular images.
set -eu
[ "$#" -eq 3 ] || { echo "usage: init <image-directory> <job-directory> <start|checkpoint|resume>" >&2; exit 2; }
images=$1
job=$2
action=$3
if [ "$action" = backup-only ]; then export ACM_INSTALL_READONLY=1; fi
busybox=${ACM_FIXTURE_BUSYBOX:-/bin/busybox}
bb() {
    if [ -n "${ACM_FIXTURE_QEMU:-}" ]; then "$ACM_FIXTURE_QEMU" "$busybox" "$@"
    else "$busybox" "$@"
    fi
}

. "${ACM_DEVICE_ADAPTER:-/device-adapter.sh}"
if [ -n "${ACM_MAINT_PROGRESS:-}" ]; then
    . "${ACM_MAINT_PROGRESS_SCRIPT:-/maintenance-progress.sh}"
else
    progress_stage() { :; }
    progress_hash() { bb sha256sum "$1"; }
fi
adapter_init || exit 10
partitions='nanda nandb nandc nandd nande nandf nandg'
for part in $partitions; do
    path=$(adapter_path "$part") && adapter_check "$path" || exit 10
done
live_c_path=$(adapter_path nandc)
live_b_path=$(adapter_path nandb)
digest() {
    result=$(progress_hash "$1") || return 1
    printf '%s\n' "${result%% *}"
}
verify() {
    adapter_flush "$1" && first=$(digest "$1") &&
        adapter_flush "$1" && second=$(digest "$1") &&
        [ "$first" = "$2" ] && [ "$second" = "$2" ]
}
record() {
    printf '%s\n' "$1" >>"$job/journal" && bb sync
}
prior_digest() {
    bb awk -v file="$1.img" '$2 == file { print $1; found++ } END { exit found != 1 }' "$job/backup/SHA256SUMS"
}
rollback() {
    bad=0
    for part in $1; do
        expected=$(prior_digest "$part") &&
            verify "$job/backup/$part.img" "$expected" &&
            progress_stage "maint-write-${part#nand}" &&
            adapter_write "$part" "$job/backup/$part.img" &&
            progress_stage "maint-verify-${part#nand}" &&
            verify "$(adapter_path "$part")" "$expected" || bad=1
    done
    if [ "$bad" -eq 0 ]; then
        record rollback-verified
        exit 20
    fi
    record rollback-failed
    exit 21
}

backup_partitions() {
    bb mkdir "$job/backup" || exit 14
    index=0
    for part in $partitions; do
        index=$((index + 1))
        progress_stage "dump-$index"
        path=$(adapter_path "$part") &&
            expected=$(digest "$path") &&
            adapter_backup "$path" "$job/backup/$part.img" &&
            verify "$job/backup/$part.img" "$expected" || exit 14
        printf '%s  %s.img\n' "$expected" "$part" >>"$job/backup/SHA256SUMS"
    done
}

verify_pc_backup() {
    [ -f "$job/backup/pc-verified" ] && [ ! -L "$job/backup/pc-verified" ] &&
        [ -f "$job/backup/SHA256SUMS" ] && [ ! -L "$job/backup/SHA256SUMS" ] &&
        [ "$(bb cat "$job/backup/pc-verified")" = "$(digest "$job/backup/SHA256SUMS")" ] || exit 14
    for part in $partitions; do
        [ -f "$job/backup/$part.img" ] && [ ! -L "$job/backup/$part.img" ] &&
            [ "$(digest "$job/backup/$part.img")" = "$(prior_digest "$part")" ] || exit 14
    done
    verify "$live_c_path" "$(prior_digest nandc)" &&
        verify "$live_b_path" "$(prior_digest nandb)" || exit 12
}

if [ "$action" = backup-only ]; then
    [ ! -e "$job/journal" ] || exit 11
    backup_partitions
    record backup-verified
    exit 0
fi

for part in nandc nandb; do
    [ -f "$job/target/$part.img" ] && [ ! -L "$job/target/$part.img" ] || exit 10
done
target_c=$(digest "$job/target/nandc.img")
target_b=$(digest "$job/target/nandb.img")
for part in nandc nandb; do
    [ "$(adapter_size "$(adapter_path "$part")")" = "$(bb wc -c <"$job/target/$part.img")" ] || exit 13
done
case "$action" in
    start|checkpoint)
        live_c=$(digest "$live_c_path")
        live_b=$(digest "$live_b_path")
        bb grep -Fx "$live_c $live_b" "$job/allowed-pairs" >/dev/null || exit 12
        if [ "$live_c" = "$target_c" ] && [ "$live_b" = "$target_b" ]; then
            printf '%s\n' already-installed
            if [ ! -e "$job/journal" ]; then record already-installed; fi
            exit 0
        fi
        [ ! -e "$job/journal" ] || exit 11
        if [ -e "$job/backup" ]; then
            progress_stage maint-verify
            verify_pc_backup
        else
            backup_partitions
        fi
        [ "$(digest "$job/backup/nandc.img")" = "$live_c" ] &&
            [ "$(digest "$job/backup/nandb.img")" = "$live_b" ] || exit 14
        printf '%s %s\n' "$target_c" "$target_b" >"$job/target-pair"
        record backup-verified
        progress_stage maint-write-c
        record write-intent-nandc
        if ! adapter_write nandc "$job/target/nandc.img" ||
           ! progress_stage maint-verify-c || ! verify "$live_c_path" "$target_c"; then
            rollback nandc
        fi
        record nandc-verified
        if [ "$action" = checkpoint ]; then
            record checkpoint-after-nandc
            exit 80
        fi
        ;;
    resume)
        [ "$(bb tail -n 1 "$job/journal")" = checkpoint-after-nandc ] || exit 11
        [ "$(bb cat "$job/target-pair")" = "$target_c $target_b" ] || exit 12
        if [ -n "${ACM_MAINT_PROGRESS:-}" ]; then
            progress_stage maint-verify
            for part in $partitions; do
                [ "$(digest "$job/backup/$part.img")" = "$(prior_digest "$part")" ] || exit 14
            done
        else
            (cd "$job/backup" && bb sha256sum -c SHA256SUMS) || exit 14
        fi
        verify "$live_c_path" "$target_c" || exit 12
        prior_b=$(prior_digest nandb)
        verify "$live_b_path" "$prior_b" || exit 12
        ;;
    *) exit 2 ;;
esac
progress_stage maint-write-b
record write-intent-nandb
if ! adapter_write nandb "$job/target/nandb.img" ||
    ! progress_stage maint-verify-b ||
    ! verify "$live_b_path" "$target_b" ||
    ! verify "$live_c_path" "$target_c"; then
    rollback 'nandb nandc'
fi
record committed
