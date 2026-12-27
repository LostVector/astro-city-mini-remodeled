# Share counters between shell pipelines and the child installer transaction.
progress_publish() {
    local phase fill
    read -r phase <"$ACM_MAINT_PROGRESS/phase" || return 1
    fill=$(( $1 * 120 / ACM_MAINT_TOTAL ))
    [ "$fill" -lt 120 ] || fill=119
    printf '%s %s %s\n' "$phase" "$fill" "$ACM_MAINT_MINUTES" >"$ACM_MAINT_STATE.new" &&
        bb mv -f "$ACM_MAINT_STATE.new" "$ACM_MAINT_STATE"
}

progress_stage() {
    [ -n "${ACM_MAINT_PROGRESS:-}" ] || return 0
    local up completed
    read -r up _ </proc/uptime || up=unknown
    printf '[%s] stage %s\n' "$up" "$1"
    printf '%s\n' "$1" >"$ACM_MAINT_PROGRESS/phase"
    read -r completed <"$ACM_MAINT_PROGRESS/bytes" || return 1
    progress_publish "$completed"
}

progress_add() {
    local completed
    read -r completed <"$ACM_MAINT_PROGRESS/bytes" || return 1
    completed=$((completed + $1))
    printf '%s\n' "$completed" >"$ACM_MAINT_PROGRESS/bytes"
    progress_publish "$completed"
}

progress_size() {
    if [ -b "$1" ]; then bb blockdev --getsize64 "$1"
    else bb wc -c <"$1"
    fi
}

progress_stream() {
    local source=$1 destination=${2:-} remaining offset=0 bytes
    remaining=$(progress_size "$source") || return 1
    while [ "$remaining" -gt 0 ]; do
        bytes=4194304
        [ "$remaining" -ge "$bytes" ] || bytes=$remaining
        if [ -n "$destination" ]; then
            bb dd "if=$source" "of=$destination" bs=4194304 "skip=$offset" "seek=$offset" count=1 conv=notrunc 2>/dev/null || return 1
        else
            bb dd "if=$source" bs=4194304 "skip=$offset" count=1 2>/dev/null || return 1
        fi
        progress_add "$bytes" || return 1
        offset=$((offset + 1))
        remaining=$((remaining - bytes))
    done
}

progress_hash() {
    if [ -z "${ACM_MAINT_PROGRESS:-}" ]; then
        bb sha256sum "$1"
    else
        (set -o pipefail; progress_stream "$1" | bb sha256sum)
    fi
}
