/* SPDX-License-Identifier: GPL-2.0-only */
#include "check-identity.h"

static int __init kit_opp_guard_init(void)
{
    if (!kit_identity_matches())
        goto mismatch;
    pr_info("kit-opp-guard: kit #31 build and ARISC text matched\n");
    return 0;

mismatch:
    pr_warn("kit-opp-guard: unexpected running kernel; operating point unchanged\n");
    return -ENODEV;
}

static void __exit kit_opp_guard_exit(void)
{
}

module_init(kit_opp_guard_init);
module_exit(kit_opp_guard_exit);
MODULE_LICENSE("GPL");
MODULE_DESCRIPTION("Read-only identity probe for the pinned ACM kit kernel");
