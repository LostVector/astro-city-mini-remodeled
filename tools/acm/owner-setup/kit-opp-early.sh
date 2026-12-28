# Source from the test stick's PID 1 before starting guards or the menu.
kit_opp_prepare() {
    KIT_OPP_MODE=kit-stock
    kit_policy=/sys/devices/system/cpu/cpu0/cpufreq
    kit_result=/sys/module/kit_opp_actuator/parameters/result
    kit_rail=/sys/class/regulator/regulator.3/microvolts

    [ "$$" -eq 1 ] || return 1
    if [ -e "$3" ]; then
        KIT_OPP_MODE=kit-stock-control
    elif [ -r "$1" ]; then
        read -r kit_prior_min <"$kit_policy/scaling_min_freq" || return 1
        if printf '%s\n' userspace >"$kit_policy/scaling_governor" &&
            printf '%s\n' 1200000 >"$kit_policy/scaling_min_freq" &&
            printf '%s\n' 1200000 >"$kit_policy/scaling_max_freq" &&
            printf '%s\n' 1200000 >"$kit_policy/scaling_setspeed" &&
            read -r kit_frequency <"$kit_policy/scaling_cur_freq" &&
            [ "$kit_frequency" = 1200000 ]; then
            kit_voltage=unavailable
            if [ -r "$kit_rail" ]; then
                read -r kit_voltage <"$kit_rail" || kit_voltage=unavailable
            fi
            printf 'owner kit: parked at 1200 MHz for module load; observed microvolts=%s\n' "$kit_voltage"
            if "$2" insmod "$1"; then
                if read -r kit_row_result <"$kit_result" && [ "$kit_row_result" = 1 ]; then
                    KIT_OPP_MODE=kit-module
                else
                    printf '%s\n' 'owner kit: ARISC update not confirmed; check the observed rail'
                fi
            fi
        fi
        printf '%s\n' 1344000 >"$kit_policy/scaling_max_freq" &&
            printf '%s\n' "$kit_prior_min" >"$kit_policy/scaling_min_freq" || return 1
    fi

    if [ "$KIT_OPP_MODE" = kit-module ]; then
        printf '%s\n' 'owner kit: ARISC acknowledged the 1344 MHz / 1.40 V row'
    else
        printf '%s\n' 'owner kit: 1344 MHz at kit 1.46 V (module not applied)'
    fi
}
