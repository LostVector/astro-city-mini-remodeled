# Shared allowlist for the dispatcher and supervisor.
overlay_game() {
    case "$1" in
        [Vv][Ff]2) overlay_name=VF2; overlay_rom=vf2.zip ;;
        [Dd][Aa][Yy][Tt][Oo][Nn][Aa]) overlay_name=DAYTONA; overlay_rom=daytona.zip ;;
        *) return 1 ;;
    esac
}

# The codec's ALSA read can return a different number from the last value
# programmed by astromenu. Use the driver's write trace from this menu
# instance, and fall back to the stock volume index in settings.dat.
overlay_menu_gain() {
    local value
    value=$(dmesg | awk -v since="$2" '
        /set vol to [0-9]+$/ {
            stamp=$0
            sub(/^\[[[:space:]]*/, "", stamp)
            sub(/\].*/, "", stamp)
            if (stamp+0 >= since+0) value=$NF
        }
        END {if (value!="") print value}')
    case "$value" in
        0|32|45|55|60|63) printf '%s\n' "$value"; return ;;
    esac
    value=$(sed -n '4{p;q;}' "$1/savedata/settings.dat" 2>/dev/null | tr -d '\r')
    case "$value" in
        0) echo 0 ;; 1) echo 32 ;; 2) echo 45 ;;
        3) echo 55 ;; 4) echo 60 ;; 5) echo 63 ;;
        *) return 1 ;;
    esac
}


# The FAT filesystem is shared by both games and mounted read-only while idle.
# Match the game's flock and the bridge init's remount/write/sync/remount order.
overlay_usb_device() {
    awk '$2 == "/mnt/vf2" && $3 == "vfat" { print $1; exit }' /proc/mounts
}

overlay_usb_is_ro() {
    awk '$2 == "/mnt/vf2" && $3 == "vfat" && $4 ~ /(^|,)ro(,|$)/ { found=1 }
         END { exit !found }' /proc/mounts
}

overlay_usb_remount() {
    local mode="$1" device="$2" flags
    flags=$(awk '$2 == "/mnt/vf2" && $3 == "vfat" {
        n=split($4,opts,",")
        for(i=1;i<=n;i++)
            if(opts[i] ~ /^(nosuid|nodev|noexec|sync|dirsync|noatime|nodiratime|relatime|strictatime)$/)
                printf ",%s", opts[i]
        exit
    }' /proc/mounts)
    mount -o "remount,$mode$flags" "$device" /mnt/vf2
}

overlay_usb_restore_ro() {
    local device="$1" attempt synced=0
    overlay_usb_is_ro && return 0
    sync || synced=1
    for attempt in 1 2 3; do
        if overlay_usb_remount ro "$device" && overlay_usb_is_ro; then return "$synced"; fi
    done
    return 1
}

overlay_usb_log() {
    awk -v begin="$1" -v end="$2" -v op="$3" -v rc="$4" \
        'BEGIN { printf "USB_WRITE operation=%s duration_ms=%s rc=%s\n", op, (begin!="" && end!="" ? sprintf("%.0f", (end-begin)*1000) : "unknown"), rc }' >&2
}

overlay_usb_write() (
    # BusyBox ash unwinds function locals before running this subshell's EXIT trap.
    usb_operation=$1
    shift
    usb_device=$(overlay_usb_device)
    [ -n "$usb_device" ] || return 1
    flock -n -x 9 || return 1
    read -r usb_started _ </proc/uptime || usb_started=
    trap 'usb_status=$?; trap "" HUP INT TERM
        overlay_usb_restore_ro "$usb_device" || usb_status=1
        read -r usb_ended _ </proc/uptime || usb_ended=
        overlay_usb_log "$usb_started" "$usb_ended" "$usb_operation" "$usb_status"
        exit "$usb_status"' EXIT
    trap 'exit 143' HUP INT TERM
    overlay_usb_remount rw "$usb_device" || return 1
    overlay_usb_is_ro && return 1
    "$@"
) 9>/tmp/vf2-usb-write.lock

overlay_usb_close_interrupted_write() (
    local device
    device=$(overlay_usb_device)
    [ -n "$device" ] || return 0
    flock -n -x 9 || return 1
    overlay_usb_restore_ro "$device"
) 9>/tmp/vf2-usb-write.lock

# A game can die between publishing the thumbnail and replacing the BIN.
# Recover while no one is running the title or displaying its stock cards.
overlay_recover_slots() {
    local dir="$1" slot
    [ -d "$dir" ] || return 0
    for slot in 0 1; do
        if [ -e "$dir/000$slot.transaction" ] || [ -e "$dir/000$slot.next.bin" ] ||
                [ -e "$dir/000$slot.next.png" ] || [ -e "$dir/000$slot.prev.png" ] ||
                [ -e "$dir/000$slot.old-png" ]; then
            overlay_usb_write recovery overlay_recover_pending_slots "$dir"
            return $?
        fi
    done
}

overlay_recover_pending_slots() {
    local dir="$1" slot stem
    [ -d "$dir" ] || return 0
    for slot in 0 1; do
        stem="$dir/000$slot"
        if [ -e "$stem.transaction" ] && [ -e "$stem.next.bin" ]; then
            if [ -e "$stem.prev.png" ]; then
                mv -f "$stem.prev.png" "$stem.png" || return 1
            elif [ ! -e "$stem.old-png" ]; then
                rm -f "$stem.png" || return 1
            fi
            sync || return 1
        fi
        rm -f "$stem.transaction" || return 1
        sync || return 1
        rm -f "$stem.next.bin" "$stem.next.png" "$stem.prev.png" "$stem.old-png" || return 1
    done
}

# Optional owner-generated title artwork. All writable paths live on the
# verified USB volume or in /tmp. Fixed names restrict which images we use.
overlay_title_cards() {
    case "$1" in
        VF2) number=050 ;;
        DAYTONA) number=051 ;;
        *) return 1 ;;
    esac
    printf '%s\n' "new_game_${number}.png" \
        "game_details_hi_${number}_1.png" "game_details_hi_${number}_2.png" \
        "game_details_hi_${number}_3.png"
}

overlay_card_hash() {
    [ -f "$1" ] || return 1
    sha256sum "$1" | awk '{print $1}'
}

overlay_card_expected() {
    awk -v card="$2" '$2 == card && length($1) == 64 && $1 ~ /^[a-f0-9]+$/ {print $1}' "$1"
}

overlay_publish_title_cards() {
    published=0
    errors=0
    for card in $(overlay_title_cards "$overlay_name"); do
        expected=$(overlay_card_expected "$art_seed" "$card") || continue
        [ -n "$expected" ] || continue
        actual=$(overlay_card_hash "$art_images/$card") || continue
        [ "$actual" = "$expected" ] || continue
        case "$card" in new_game_*) variant=new ;; *) variant=detail ;; esac
        pending="$art_journal/$overlay_name.$card.next"
        cp "$art_tmp/$variant.png" "$pending" || { errors=1; continue; }
        digest=$(overlay_card_hash "$pending") || { errors=1; continue; }
        [ -n "$digest" ] || { errors=1; continue; }
        [ "$(overlay_card_hash "$art_images/$card")" = "$expected" ] || continue
        printf '%s\n' "$digest" >"$art_journal/$card.published" || { errors=1; continue; }
        mv -f "$pending" "$art_images/$card" || { errors=1; continue; }
        published=1
    done
    [ "$errors" -eq 0 ] || return 1
    if [ "$published" -eq 1 ]; then
        printf '%s\n' "$overlay_name" >"$art_journal/$overlay_name.complete"
    fi
}

overlay_title_hash_matches() {
    case "$1:$2" in
        VF2:2dff7a8b505c8ca675256be3b38b81bf7ac66bc6fbe6c27c8902ef347f4209c1|\
        VF2:a6cf84cae8b14d5f9b4bca544316756d9ea4ed7572ea06da26830199c4ad76c6|\
        DAYTONA:864e588d3122867134d5752ecacfd543ef0fe700403e7367f83dd54d3f843281|\
        DAYTONA:91a30cbf1910d945502fa348822485a8d8efd01a96a380df0b640ae9e61f70f3)
            return 0 ;;
        *) return 1 ;;
    esac
}

overlay_sample_title() (
    art_journal=/mnt/vf2/vf2/menu-art
    [ -s "$art_journal/$overlay_name.sha256" ] &&
        [ ! -e "$art_journal/$overlay_name.complete" ] &&
        [ -x "$base/compose-icon" ] || exit 0

    "$base/compose-icon" --watch-player-input "$job/title-input-ready" "$job/title-input-stop" &
    input_pid=$!
    worker=
    trap 'if [ -n "$worker" ]; then kill "$worker" 2>/dev/null || :; wait "$worker" 2>/dev/null || :; fi
          kill "$input_pid" 2>/dev/null || :; wait "$input_pid" 2>/dev/null || :' EXIT
    trap 'exit 0' HUP INT TERM
    while kill -0 "$game" 2>/dev/null && kill -0 "$input_pid" 2>/dev/null &&
            [ ! -e "$job/title-input-stop" ]; do
        if [ -e "$job/go" ] && [ -e "$job/title-input-ready" ]; then
            "$base/compose-icon" --scanout "$job/title.ppm" 270 &
            worker=$!
            sampled=0
            wait "$worker" && sampled=1
            worker=
            if [ "$sampled" -eq 1 ]; then
                actual=$("$base/compose-icon" --idle-hash "$job/title.ppm") || exit 1
                actual=${actual%% *}
                if overlay_title_hash_matches "$overlay_name" "$actual" && kill -0 "$input_pid" 2>/dev/null &&
                        [ ! -e "$job/title-input-stop" ]; then
                    printf '%s\n' "$actual" >"$job/title-match"
                    exit 0
                fi
            fi
        fi
        sleep 0.5 &
        worker=$!
        wait "$worker" || exit 0
        worker=
    done
)

overlay_finish_title() (
    art_journal=/mnt/vf2/vf2/menu-art
    art_images=/mnt/vf2/vf2/stock/images
    art_seed="$art_journal/$overlay_name.sha256"
    art_tmp=$job
    [ -s "$job/title-match" ] || exit 0
    read -r expected <"$job/title-match"
    [ "$expected" = "$(overlay_card_hash "$job/title.ppm")" ] || exit 1
    overlay_title_hash_matches "$overlay_name" "$expected" || exit 1
    for variant in new detail; do
        "$base/compose-icon" --title-card "$job/title.ppm" "$job/$variant.png" "$variant" || exit 1
    done
    overlay_usb_write title-cards overlay_publish_title_cards &&
        overlay_mount_title_cards /usr/astro
)

overlay_mount_title_cards() (
    art_journal=/mnt/vf2/vf2/menu-art
    art_images=/mnt/vf2/vf2/stock/images
    [ -d "$art_journal" ] && [ -n "$(overlay_usb_device)" ] || exit 0
    for game in VF2 DAYTONA; do
        for card in $(overlay_title_cards "$game"); do
            [ -s "$art_journal/$card.published" ] || continue
            read -r expected <"$art_journal/$card.published" || continue
            [ -n "$expected" ] && [ "$(overlay_card_hash "$art_images/$card")" = "$expected" ] || continue
            destination="$1/images/$card"
            [ -f "$destination" ] || continue
            awk -v destination="$destination" '$2 == destination {found=1} END {exit !found}' /proc/mounts && continue
            mount --bind "$art_images/$card" "$destination" || return 1
        done
    done
)
