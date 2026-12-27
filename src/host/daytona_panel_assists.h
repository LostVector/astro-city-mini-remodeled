#pragma once
#include <algorithm>
#include <cstdlib>

namespace daytona_panel_assists {

inline int wheel(int steering, int speed, bool enabled)
{
    const int reduction = std::clamp((std::clamp(speed, 0, 340) - 120) / 4, 0, 48);
    return enabled ? 128 + (steering - 128) * (100 - reduction) / 100 : steering;
}

inline int throttle(int pedal, int steering, int speed, int direction, bool corner_lift, bool soft_launch)
{
    if (corner_lift && direction && std::abs(steering - 128) >= 12 && speed >= 185)
        pedal = std::min(pedal, 160);
    if (soft_launch)
        pedal = std::min(pedal, 128 + std::clamp(speed, 0, 120) * 96 / 120);
    return pedal;
}

}
