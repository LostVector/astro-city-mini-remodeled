#!/bin/busybox sh
# Transaction logic for a ramdisk replay. Device nodes are intentionally rejected.
set -eu
[ "$#" -eq 3 ] || { echo "usage: init <image-directory> <job-directory> <start|checkpoint|resume>" >&2; exit 2; }
images=$1
job=$2
action=$3
busybox=${ACM_FIXTURE_BUSYBOX:-/bin/busybox}
bb() {
    if [ -n "${ACM_FIXTURE_QEMU:-}" ]; then "$ACM_FIXTURE_QEMU" "$busybox" "$@"
    else "$busybox" "$@"
    fi
}

partitions='nanda nandb nandc nandd nande nandf nandg'
for part in $partitions; do
    path="$images/$part.img"
    [ -f "$path" ] && [ ! -L "$path" ] || exit 10
done
for part in nandc nandb; do
    [ -f "$job/target/$part.img" ] && [ ! -L "$job/target/$part.img" ] || exit 10
done
digest() {
    result=$(bb sha256sum "$1") || return 1
    printf '%s\n' "${result%% *}"
}
verify() {
    first=$(digest "$1") && second=$(digest "$1") &&
        [ "$first" = "$2" ] && [ "$second" = "$2" ]
}
record() {
    printf '%s\n' "$1" >>"$job/journal" && bb sync
}
write_part() {
    [ -f "$images/$1.img" ] && [ ! -L "$images/$1.img" ] &&
        bb dd "if=$2" "of=$images/$1.img" bs=1048576 conv=notrunc && bb sync
}
prior_digest() {
    bb awk -v file="$1.img" '$2 == file { print $1; found++ } END { exit found != 1 }' "$job/backup/SHA256SUMS"
}
rollback() {
    bad=0
    for part in $1; do
        expected=$(prior_digest "$part") &&
            verify "$job/backup/$part.img" "$expected" &&
            write_part "$part" "$job/backup/$part.img" &&
            verify "$images/$part.img" "$expected" || bad=1
    done
    if [ "$bad" -eq 0 ]; then
        record rollback-verified
        exit 20
    fi
    record rollback-failed
    exit 21
}

target_c=$(digest "$job/target/nandc.img")
target_b=$(digest "$job/target/nandb.img")
for part in nandc nandb; do
    [ "$(bb wc -c <"$images/$part.img")" = "$(bb wc -c <"$job/target/$part.img")" ] || exit 13
done
case "$action" in
    start|checkpoint)
        [ ! -e "$job/journal" ] || exit 11
        live_c=$(digest "$images/nandc.img")
        live_b=$(digest "$images/nandb.img")
        bb grep -Fx "$live_c $live_b" "$job/allowed-pairs" >/dev/null || exit 12
        if [ "$live_c" = "$target_c" ] && [ "$live_b" = "$target_b" ]; then
            record already-installed
            exit 0
        fi
        bb mkdir "$job/backup" || exit 14
        for part in $partitions; do
            expected=$(digest "$images/$part.img") &&
                bb cp "$images/$part.img" "$job/backup/$part.img" &&
                verify "$job/backup/$part.img" "$expected" || exit 14
            printf '%s  %s.img\n' "$expected" "$part" >>"$job/backup/SHA256SUMS"
        done
        [ "$(digest "$job/backup/nandc.img")" = "$live_c" ] &&
            [ "$(digest "$job/backup/nandb.img")" = "$live_b" ] || exit 14
        printf '%s %s\n' "$target_c" "$target_b" >"$job/target-pair"
        record backup-verified
        record write-intent-nandc
        if ! write_part nandc "$job/target/nandc.img" || ! verify "$images/nandc.img" "$target_c"; then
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
        (cd "$job/backup" && bb sha256sum -c SHA256SUMS) || exit 14
        verify "$images/nandc.img" "$target_c" || exit 12
        prior_b=$(prior_digest nandb)
        verify "$images/nandb.img" "$prior_b" || exit 12
        ;;
    *) exit 2 ;;
esac
record write-intent-nandb
if ! write_part nandb "$job/target/nandb.img" ||
    ! verify "$images/nandb.img" "$target_b" ||
    ! verify "$images/nandc.img" "$target_c"; then
    rollback 'nandb nandc'
fi
record committed
