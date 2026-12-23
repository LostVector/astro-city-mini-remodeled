#!/bin/sh
# Called once by the stock supervisor before it starts the menu.
set -u
runtime=${ACM_OVERLAY_RUNTIME:-/usr/astro/vf2}
stick=${ACM_DIAG_STICK:-/mnt/vf2}
bb=${ACM_OVERLAY_BUSYBOX:-/bin/busybox}
diag=$stick/vf2/diag
marker=$diag/run-dural-once
[ -f "$marker" ] || exit 0
. "$runtime/overlay-games.sh"
read -r boot_id </proc/sys/kernel/random/boot_id || exit 1
case "$boot_id" in ''|*[!0-9a-f-]*) exit 1 ;; esac
ram=$("$bb" mktemp -d /tmp/vf2-dural.XXXXXX) || exit 1
running=$marker.running-$boot_id
target=$diag/results-$boot_id

claim() {
    [ ! -e "$running" ] && [ ! -e "$target" ] &&
        "$bb" mv "$marker" "$running"
}
publish() {
    stage=$target.partial
    copied=0
    if "$bb" mkdir "$stage" && "$bb" cp -R "$ram/." "$stage" && "$bb" mv "$stage" "$target"; then
        copied=1
    fi
    "$bb" mv -f "$running" "$marker.done" && [ "$copied" -eq 1 ]
}
overlay_usb_write dural-claim claim || exit 1

warn_screen() {
    printf '%s\n' "DIAGNOSTIC RUNNING - DON'T TOUCH CONTROLS" >&2
    [ -x "$runtime/kit-diag-status" ] || return 0
    printf '%s\n' 'diag 0' >"$ram/status-screen"
    "$runtime/kit-diag-status" "$ram/status-screen" &
    display_pid=$!
    "$bb" sleep 3
    kill "$display_pid" 2>/dev/null || :
    wait "$display_pid" 2>/dev/null || :
}

replay() {
    run=$ram/replay-$1
    "$bb" mkdir -p "$run/guard" || return 1
    overlay_usb_is_ro || return 1
    VF2_FRAME_TRACE="$run/frames.csv" ACM_OVERLAY_STATE="$run/state" \
        ACM_OVERLAY_ROMS="$stick/roms" \
        ACM_OVERLAY_DIAG_RECEIPTS="$run/guard" \
        "$runtime/run-overlay-game" VF2 --load-state "$diag/dural.checkpoint" \
        --script "$diag/dural.script" --frames 2369 >"$run/game.log" 2>&1
    result=$?
    printf '%s\n' "$result" >"$run/exit-status"
    "$bb" grep -E 'state hash:|underruns|dropped ticks' "$run/game.log" >"$run/game-summary.txt" || :
    if [ -s "$run/frames.csv" ]; then
        for metric in swap_start_ns swap_end_ns; do
        "$bb" awk -F, -v metric="$metric" '
            NR == 1 { for (j=1;j<=NF;j++) if ($j==metric) s=j; next }
            $1 != 2102 + NR { bad_ticks=1 }
            s && $s+0>0 {
                presents++
                if (previous && $s+0>previous) {
                    interval=($s-previous)/1000000
                    values[++n]=interval
                    sum+=interval
                    if (interval>1000/57.52) missed++
                }
                previous=$s+0
            }
            END {
                for (i=2;i<=n;i++) {
                    v=values[i]
                    for (j=i-1;j>0 && values[j]>v;j--) values[j+1]=values[j]
                    values[j+1]=v
                }
                printf "metric=%s ticks=%d presents=%d intervals=%d deadline_ms=%.6f over_period=%d\n",metric,NR-1,presents,n,1000/57.52,missed
                # The replay loads tick 2100 and the release warms up three
                # ticks internally. Trace rows cover ticks 2104 through 2369.
                if (!n || bad_ticks || NR!=267) exit 1
                printf "mean_ms=%.6f p50_ms=%.6f p95_ms=%.6f p99_ms=%.6f max_ms=%.6f\n",sum/n,(values[int((n+1)/2)]+values[int((n+2)/2)])/2,values[int((95*n+99)/100)],values[int((99*n+99)/100)],values[n]
            }' "$run/frames.csv" || result=1
        done >"$run/frame-summary.txt"
    else
        result=1
    fi
    return "$result"
}

warn_screen
"$bb" cat /proc/cmdline >"$ram/cmdline.txt"
"$bb" cat /proc/version >"$ram/kernel-version.txt"
"$bb" cat /etc/vf2-opp-cap >"$ram/opp-cap.txt" 2>/dev/null || :
"$bb" sha256sum "$runtime/run-overlay-game" "$runtime/vf2-acm" \
    "$runtime/env.sh" "$runtime/profile.sh" "$runtime/clock-watch" \
    "$runtime/lcd-guardian" "$runtime/mbus-guardian" "$runtime/lcd-pace.so" \
    "$runtime/sim-affinity.so" >"$ram/runtime.sha256" 2>"$ram/runtime-hash-errors.txt" || :
status=0
for pass in 1 2; do
    "$bb" sha256sum /dev/nandb /dev/nandc >"$ram/nand-$pass.sha256" || status=1
done
"$bb" cmp "$ram/nand-1.sha256" "$ram/nand-2.sha256" || status=1
if [ "$status" -eq 0 ] &&
    "$bb" sha256sum "$diag/dural.checkpoint" "$diag/dural.script" "$stick/roms/vf2.zip" >"$ram/inputs.sha256"; then
    replay 1 || status=1
    replay 2 || status=1
else
    status=1
fi
printf '%s\n' "$status" >"$ram/result"
if ! overlay_usb_write dural-publish publish; then
    echo "VF2 diagnostic publish failed; receipts remain at $ram" >&2
    exit 1
fi
"$bb" rm -rf "$ram"
exit "$status"
