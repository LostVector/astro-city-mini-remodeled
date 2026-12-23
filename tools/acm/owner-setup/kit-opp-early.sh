# Source from the test stick's PID 1 before starting guards or the menu.
# The caller must use KIT_OPP_CAP for every later launch and clock watcher.
kit_opp_prepare() {
    KIT_OPP_CAP=1200000
    kit_policy=/sys/devices/system/cpu/cpu0/cpufreq
    kit_result=/sys/module/kit_opp_actuator/parameters/result
    kit_rail=/sys/class/regulator/regulator.3/microvolts

    [ "$$" -eq 1 ] || return 1
    read -r kit_prior_min <"$kit_policy/scaling_min_freq" || return 1
    printf '%s\n' userspace >"$kit_policy/scaling_governor" &&
        printf '%s\n' 1200000 >"$kit_policy/scaling_min_freq" &&
        printf '%s\n' 1200000 >"$kit_policy/scaling_max_freq" &&
        printf '%s\n' 1200000 >"$kit_policy/scaling_setspeed" || return 1
    read -r kit_frequency <"$kit_policy/scaling_cur_freq" || return 1
    [ "$kit_frequency" = 1200000 ] || return 1
    kit_voltage=unavailable
    if [ -r "$kit_rail" ]; then
        read -r kit_voltage <"$kit_rail" || kit_voltage=unavailable
    fi
    printf 'owner kit: parked at 1200 MHz; observed microvolts=%s\n' "$kit_voltage"

    if [ -r "$1" ] && "$2" insmod "$1" &&
        read -r kit_row_result <"$kit_result" && [ "$kit_row_result" = 1 ]; then
        KIT_OPP_CAP=1344000
        printf '%s\n' 'owner kit: ARISC row accepted; boosted guard will verify frequency and cooling'
    else
        printf '%s\n' 'owner kit: ARISC update unavailable; 1200 MHz for this boot'
    fi
    # Leave max parked until the selected guard starts its launch checks.
	printf '%s\n' "$kit_prior_min" >"$kit_policy/scaling_min_freq"
}
