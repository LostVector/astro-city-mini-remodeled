#!/bin/sh
set -eu
[ "$#" -eq 1 ] || { echo "Usage: $0 <stick runtime env.sh>" >&2; exit 2; }
env_file=$(cd "$(dirname "$1")" && pwd)/$(basename "$1")
unset VF2_PRESENT_AT_TICK VF2_PACE_SPIN_US
. "$env_file"
if [ "${VF2_PRESENT_AT_TICK:-}" != 1 ] || [ "${VF2_PACE_SPIN_US:-}" != 1000 ]; then
    echo "VF2 release env must set tick-present and a 1000 us pacing spin: $env_file" >&2
    exit 1
fi
