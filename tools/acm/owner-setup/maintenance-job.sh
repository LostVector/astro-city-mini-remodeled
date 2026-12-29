#!/bin/busybox sh
# Run one job. The boot wrapper selects cabinet mode; tests use the fixture backend.
set -eu
images=$1
maint=$2
install=$3
busybox=${ACM_FIXTURE_BUSYBOX:-/bin/busybox}
bb() {
    if [ -n "${ACM_FIXTURE_QEMU:-}" ]; then "$ACM_FIXTURE_QEMU" "$busybox" "$@"
    else "$busybox" "$@"
    fi
}
. "${ACM_MAINT_PROGRESS_SCRIPT:-/maintenance-progress.sh}"
digest() {
    local output
    output=$(progress_hash "$1") || return 1
    printf '%s\n' "${output%% *}"
}
plain() { [ -f "$1" ] && [ ! -L "$1" ]; }
verify() {
    local pass actual
    for pass in 1 2; do
        adapter_flush "$1" && actual=$(digest "$1") || return 1
        printf 'readback %s %s %s\n' "$pass" "$actual" "$1"
        [ "$actual" = "$2" ] || return 1
    done
}

parts='nanda nandb nandc nandd nande nandf nandg'
job=$install
. "${ACM_DEVICE_ADAPTER:-/device-adapter.sh}"
. "${ACM_MAINT_PINS:-/maintenance-pins.sh}"
adapter_init || exit 10
for part in $parts; do adapter_check "$(adapter_path "$part")" || exit 10; done
plain "$maint/job" || exit 10
action=${ACM_MAINT_ACTION:-$(bb cat "$maint/job")}
case "$action" in dump|restore-C|restore-B|install-checkpoint|install-resume|owner-backup|owner-install|owner-restore|owner-restore-C|owner-restore-B|owner-update-C|owner-rollback-C|owner-center-C) ;; *) exit 10 ;; esac
case "$action" in
    owner-update-C|owner-rollback-C|owner-center-C) ;;
    *) [ ! -e "$maint/$action.log" ] || exit 11 ;;
esac
exec >>"$maint/$action.log" 2>&1
trap 'rc=$?; trap - EXIT; printf "exit=%s\n" "$rc"; bb sync; exit "$rc"' EXIT
printf 'action=%s\n' "$action"
if [ "$adapter_mode" = cabinet ]; then bb cat /proc/cmdline; fi
live_b=$(adapter_path nandb)
live_c=$(adapter_path nandc)
backup=$maint/dump
export ACM_MAINT_STATE=${ACM_MAINT_STATE:-/bootstatus.state}
export ACM_MAINT_PROGRESS=${ACM_MAINT_PROGRESS_DIR:-/maintenance-progress}
bb mkdir -p "$ACM_MAINT_PROGRESS"
printf '0\n' >"$ACM_MAINT_PROGRESS/bytes"
total=0
for part in $parts; do
    size=$(adapter_size "$(adapter_path "$part")") || exit 10
    total=$((total + size))
done
b=$(adapter_size "$live_b")
c=$(adapter_size "$live_c")
pair=$((b+c))
case "$action" in
    owner-backup) budget=$((4*total + pair)) ;;
    dump) budget=$((4*total + 3*pair)) ;;
    restore-C|owner-restore-C) budget=$((total + 5*pair + 3*c)) ;;
    restore-B|owner-restore-B) budget=$((total + 5*pair + 3*b)) ;;
    install-checkpoint) budget=$((5*total + 9*pair + 3*c)) ;;
    install-resume) budget=$((2*total + 11*pair + b)) ;;
    owner-install) budget=$((4*total + 4*pair + 5*c + 3*b)) ;;
    owner-restore) budget=$((total + 9*pair)) ;;
    owner-update-C|owner-rollback-C|owner-center-C) budget=$((total + 5*pair + 5*c)) ;;
esac
export ACM_MAINT_TOTAL=$budget
# Cabinet owner restore receipt: 554,958,848 counted bytes in about 62 s.
# Round up at 9 MB/s, with one extra minute on the write-heavy install.
rate=9000000
export ACM_MAINT_MINUTES=$(( (budget + 60*rate - 1) / (60*rate) ))
if [ "$action" = owner-install ]; then
    ACM_MAINT_MINUTES=$((ACM_MAINT_MINUTES + 1))
fi
printf 'estimated_minutes=%s bytes=%s assumed_bytes_per_second=%s\n' "$ACM_MAINT_MINUTES" "$budget" "$rate"

verify_backup() {
    local part expected
    plain "$maint/pc-verified" && plain "$backup/SHA256SUMS" || return 1
    [ "$(bb cat "$maint/pc-verified")" = "$(digest "$backup/SHA256SUMS")" ] || return 1
    for part in $parts; do
        plain "$backup/$part.img" || return 1
        expected=$(bb awk -v file="$part.img" '$2 == file { print $1; n++ } END {exit n != 1}' "$backup/SHA256SUMS") || return 1
        [ "$(digest "$backup/$part.img")" = "$expected" ] || return 1
    done
    [ "$(digest "$backup/nandb.img")" = "$archive_b" ] &&
        [ "$(digest "$backup/nandc.img")" = "$archive_c" ]
}

if [ "$action" = owner-update-C ] || [ "$action" = owner-rollback-C ] || [ "$action" = owner-center-C ]; then
    progress_stage maint-verify
    proposal=$maint/owner-splash
    expected_before=$owner_c
    expected_after=${owner_splash_c:-}
    if [ "$action" = owner-center-C ]; then
        proposal=$maint/owner-centered
        expected_before=$owner_splash_c
        expected_after=$owner_center_c
    fi
    plain "$proposal/owner-c-transition" || exit 13
    read -r expected_b before_c after_c extra <"$proposal/owner-c-transition" || exit 13
    [ "$expected_b" = "$production_b" ] && [ "$before_c" = "$expected_before" ] &&
        [ -z "$extra" ] && [ "$before_c" != "$after_c" ] || exit 13
    [ "$after_c" = "$expected_after" ] || exit 13
    before="$proposal/before-nandc.img"
    after="$proposal/nandc.img"
    plain "$before" && plain "$after" &&
        [ "$(bb wc -c <"$before")" = "$c" ] && [ "$(bb wc -c <"$after")" = "$c" ] &&
        [ "$(digest "$before")" = "$before_c" ] &&
        [ "$(digest "$after")" = "$after_c" ] || exit 13
    if [ "$action" = owner-rollback-C ]; then
        source=$before; previous=$after; next=$before_c; current=$after_c
    else
        source=$after; previous=$before; next=$after_c; current=$before_c
    fi
    backup=$install/backup
    archive_b=$factory_b
    archive_c=$factory_c
    verify_backup || exit 14
    verify "$live_b" "$expected_b" || exit 12
    journal=$maint/$action.journal
    pending=
    if [ -e "$journal" ]; then
        plain "$journal" || exit 11
        case "$(bb tail -n 1 "$journal")" in
            "write-intent-nandc $next"|"nandc-verified $next"|"rollback-intent-nandc $current")
                pending=1 ;;
            ""|"committed $next"|"rollback-verified $current"|"backup-verified $next") ;;
            *) exit 11 ;;
        esac
    else
        (set -C; : >"$journal") || exit 11
    fi
    record_c() { printf '%s %s\n' "$1" "$2" >>"$journal" && bb sync; }
    recover_c() {
        record_c rollback-intent-nandc "$current" &&
            progress_stage maint-write-c &&
            adapter_write nandc "$previous" && verify "$live_c" "$current" &&
            verify "$live_b" "$expected_b" &&
            record_c rollback-verified "$current"
    }
    if [ -n "$pending" ]; then
        if recover_c; then exit 20; fi
        exit 21
    fi
    if [ "$(digest "$live_c")" = "$next" ]; then
        verify "$live_c" "$next" || exit 21
        record_c committed "$next"
        exit 0
    fi
    verify "$live_c" "$current" || exit 12
    record_c backup-verified "$next"
    progress_stage maint-write-c
    record_c write-intent-nandc "$next"
    if ! adapter_write nandc "$source" || ! progress_stage maint-verify-c ||
       ! verify "$live_c" "$next" || ! verify "$live_b" "$expected_b"; then
        if recover_c; then exit 20; fi
        exit 21
    fi
    record_c nandc-verified "$next"
    record_c committed "$next"
    exit 0
fi

if [ "$action" = owner-backup ]; then
    progress_stage maint-verify
    [ "$(digest "$live_b")" = "$factory_b" ] &&
        [ "$(digest "$live_c")" = "$factory_c" ] || exit 12
    backup_job=$install/factory-backup-session
    [ ! -e "$backup_job" ] && bb mkdir "$backup_job" || exit 14
    ACM_INSTALL_READONLY=1 bb sh "${ACM_INSTALL_SCRIPT:-/installer-init.sh}" "$images" "$backup_job" backup-only
    exit 0
fi

if [ "$action" = owner-install ]; then
    progress_stage maint-verify
    current_b=$(digest "$live_b")
    current_c=$(digest "$live_c")
    if [ "$current_b" = "$production_b" ] &&
       { [ "$current_c" = "$owner_c" ] || [ "$current_c" = "$production_c" ] || [ "$current_c" = "${owner_splash_c:-}" ] || [ "$current_c" = "${owner_center_c:-}" ]; }; then
        if [ ! -e "$install/journal" ]; then printf 'already-installed\n' >"$install/journal"; fi
        exit 0
    fi
    if [ "$current_b" != "$factory_b" ] || [ "$current_c" != "$factory_c" ]; then
        # Unknown factory state is read-only. Report no partition contents.
        fingerprint=$maint/firmware-fingerprint.txt
        pending=$fingerprint.setup-new
        (set -C; : >"$pending") || exit 12
        for part in $parts; do
            path=$(adapter_path "$part") &&
                size=$(adapter_size "$path") &&
                hash=$(digest "$path") &&
                printf '%s %s %s\n' "$part" "$size" "$hash" >>"$pending" || exit 12
        done
        bb sync && bb mv -f "$pending" "$fingerprint" && bb sync || exit 12
        exit 12
    fi
    plain "$install/allowed-pairs" &&
        allowed=$(digest "$install/allowed-pairs") || exit 12
    { [ "$allowed" = "$owner_pairs" ] || [ "$allowed" = "${owner_splash_pairs:-}" ] || [ "$allowed" = "${owner_center_pairs:-}" ]; } || exit 12
    prefix=$install/nandb.prefix
    target_c=$install/target/nandc.img
    plain "$prefix" && [ "$(digest "$prefix")" = "$owner_prefix" ] &&
        plain "$target_c" && target_hash=$(digest "$target_c") || exit 13
    { [ "$target_hash" = "$owner_c" ] || [ "$target_hash" = "${owner_splash_c:-}" ] || [ "$target_hash" = "${owner_center_c:-}" ]; } || exit 13
    prefix_bytes=$(bb wc -c <"$prefix")
    pending_b=$install/target/nandb.pending
    (set -C; : >"$pending_b") || exit 13
    bb cat "$prefix" >"$pending_b" &&
        bb dd "if=$live_b" "of=$pending_b" "bs=$prefix_bytes" skip=1 seek=1 conv=notrunc &&
        [ "$(bb wc -c <"$pending_b")" = "$(adapter_size "$live_b")" ] &&
        [ "$(digest "$pending_b")" = "$production_b" ] || exit 13
    bb mv -f "$pending_b" "$install/target/nandb.img" || exit 13
    bb sh "${ACM_INSTALL_SCRIPT:-/installer-init.sh}" "$images" "$install" start
    exit 0
fi

archive_b=$r1b_b
archive_c=$r1b_c
case "$action" in
    owner-restore|owner-restore-*)
        backup=$install/backup
        archive_b=$factory_b
        archive_c=$factory_c
        ;;
esac

if [ "$action" = dump ]; then
    progress_stage dump-1
    [ "$(digest "$live_b")" = "$r1b_b" ] && [ "$(digest "$live_c")" = "$r1b_c" ] || exit 12
    (umask 077; bb mkdir "$backup") || exit 14
    index=0
    for part in $parts; do
        index=$((index + 1))
        progress_stage "dump-$index"
        path=$(adapter_path "$part")
        saved=$backup/$part.img
        hash=$(digest "$path") &&
            adapter_backup "$path" "$saved" &&
            [ "$(adapter_size "$path")" = "$(bb wc -c <"$saved")" ] &&
            verify "$saved" "$hash" || exit 14
        printf '%s  %s.img\n' "$hash" "$part" >>"$backup/SHA256SUMS"
    done
    verify "$live_b" "$r1b_b" && verify "$live_c" "$r1b_c" || exit 14
    exit 0
fi

# The PC independently verifies its copy, then writes the manifest hash to this
# file while the Mini is off. The digest binds approval to this specific dump.
progress_stage maint-verify
verify_backup || exit 14

if [ "$action" = owner-restore ]; then
    plain "$install/journal" && [ "$(bb tail -n 1 "$install/journal")" = committed ] || exit 11
    plain "$install/target-pair" || exit 12
    read -r installed_c installed_b <"$install/target-pair" || exit 12
    [ "$installed_b" = "$production_b" ] &&
        { [ "$installed_c" = "$production_c" ] || [ "$installed_c" = "$owner_c" ]; } || exit 12
    rollback_c=$install/target/nandc.img
    live_c_hash=$(digest "$live_c") || exit 12
    if [ "$live_c_hash" = "${owner_splash_c:-}" ]; then
        installed_c=$owner_splash_c
        rollback_c=$maint/owner-splash/nandc.img
    elif [ "$live_c_hash" = "${owner_center_c:-}" ]; then
        installed_c=$owner_center_c
        rollback_c=$maint/owner-centered/nandc.img
    fi
    verify "$live_b" "$installed_b" && verify "$live_c" "$installed_c" || exit 12
    for part in nandb nandc; do
        size=$(adapter_size "$(adapter_path "$part")") || exit 13
        rollback=$install/target/$part.img
        plain "$rollback" && [ "$(bb wc -c <"$rollback")" = "$size" ] &&
            [ "$(bb wc -c <"$backup/$part.img")" = "$size" ] || exit 13
        expected=$installed_b
        if [ "$part" = nandc ]; then expected=$installed_c; rollback=$rollback_c; fi
        [ "$(digest "$rollback")" = "$expected" ] || exit 13
    done
    journal=$maint/owner-restore.journal
    (set -C; : >"$journal") || exit 11
    record_restore() { printf '%s\n' "$1" >>"$journal" && bb sync; }
    restore_part() {
        local name=$1 source=$2 expected=$3
        progress_stage "maint-write-${name#nand}" &&
            adapter_write "$name" "$source" &&
            progress_stage "maint-verify-${name#nand}" &&
            verify "$(adapter_path "$name")" "$expected"
    }
    record_restore write-intent-nandc
    if ! restore_part nandc "$backup/nandc.img" "$factory_c"; then
        record_restore rollback-intent-nandc
        if restore_part nandc "$rollback_c" "$installed_c" &&
            verify "$live_b" "$installed_b"; then record_restore rollback-verified; exit 20; fi
        record_restore rollback-failed
        exit 21
    fi
    record_restore nandc-verified
    record_restore write-intent-nandb
    if ! restore_part nandb "$backup/nandb.img" "$factory_b"; then
        record_restore rollback-intent-nandb
        if restore_part nandb "$install/target/nandb.img" "$installed_b" &&
            restore_part nandc "$rollback_c" "$installed_c"; then
            record_restore rollback-verified
            exit 20
        fi
        record_restore rollback-failed
        exit 21
    fi
    record_restore nandb-verified
    verify "$live_c" "$factory_c" || exit 21
    record_restore factory-restored
    exit 0
fi

factory=$maint/factory
rollback_source=$backup
case "$action" in
    restore-C) part=nandc; before_b=$r1b_b; before_c=$r1b_c; target=$factory_c ;;
    restore-B) part=nandb; before_b=$r1b_b; before_c=$factory_c; target=$factory_b ;;
    owner-restore-C)
        part=nandc; before_b=$production_b; before_c=$owner_c; target=$factory_c
        factory=$backup; rollback_source=$install/target
        ;;
    owner-restore-B)
        part=nandb; before_b=$production_b; before_c=$factory_c; target=$factory_b
        factory=$backup; rollback_source=$install/target
        ;;
    install-checkpoint|install-resume)
        for part in nandb nandc; do plain "$install/target/$part.img" || exit 13; done
        [ "$(digest "$install/target/nandb.img")" = "$production_b" ] &&
            [ "$(digest "$install/target/nandc.img")" = "$production_c" ] || exit 13
        verify "$live_b" "$factory_b" || exit 12
        if [ "$action" = install-checkpoint ]; then
            verify "$live_c" "$factory_c" || exit 12
            transaction=checkpoint
        else
            verify "$live_c" "$production_c" || exit 12
            transaction=resume
        fi
        rc=0
        bb sh "${ACM_INSTALL_SCRIPT:-/installer-init.sh}" "$images" "$install" "$transaction" || rc=$?
        if [ "$transaction" = checkpoint ]; then
            if [ "$rc" != 80 ]; then
                [ "$rc" != 0 ] || exit 19
                exit "$rc"
            fi
            verify "$live_b" "$factory_b" || exit 21
        else
            [ "$rc" = 0 ] || exit "$rc"
            verify "$live_b" "$production_b" || exit 21
        fi
        verify "$live_c" "$production_c" || exit 21
        exit 0
        ;;
esac

source=$factory/$part.img
plain "$source" && [ "$(digest "$source")" = "$target" ] || exit 13
verify "$live_b" "$before_b" && verify "$live_c" "$before_c" || exit 12
live_expected=$before_b
if [ "$part" = nandc ]; then live_expected=$before_c; fi
plain "$rollback_source/$part.img" &&
    [ "$(digest "$rollback_source/$part.img")" = "$live_expected" ] || exit 13
progress_stage "maint-write-${part#nand}"
printf 'write-intent %s %s\n' "$part" "$target"
bb sync
if ! adapter_write "$part" "$source" ||
   ! progress_stage "maint-verify-${part#nand}" ||
   ! verify "$(adapter_path "$part")" "$target"; then
    printf 'rollback-intent %s\n' "$part"
    bb sync
    progress_stage "maint-write-${part#nand}"
    if adapter_write "$part" "$rollback_source/$part.img" &&
       progress_stage "maint-verify-${part#nand}" &&
       verify "$live_b" "$before_b" && verify "$live_c" "$before_c"; then exit 20; fi
    exit 21
fi
if [ "$part" = nandc ]; then verify "$live_b" "$before_b" || exit 21
else verify "$live_c" "$before_c" || exit 21
fi
printf 'verified %s %s\n' "$part" "$target"
