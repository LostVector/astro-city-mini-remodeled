/* SPDX-License-Identifier: GPL-2.0-only */
#include <linux/errno.h>
#include <linux/init.h>
#include <linux/kernel.h>
#include <linux/module.h>
#include <linux/string.h>
#include <linux/uaccess.h>
#include <linux/utsname.h>

#include "kit-identity.h"

static int __init kit_opp_guard_init(void)
{
    unsigned int index;

    if (strcmp(init_uts_ns.name.release, "3.4.113") ||
        strcmp(init_uts_ns.name.version,
               "#31 SMP PREEMPT Fri Sep 9 01:42:43 UTC 2022"))
        goto mismatch;

    for (index = 0; index < ARRAY_SIZE(kit_identity); ++index) {
        unsigned char observed[sizeof(kit_identity[index].bytes)];

        if (probe_kernel_read(observed,
                              (const void *)kit_identity[index].address,
                              sizeof(observed)) ||
            memcmp(observed, kit_identity[index].bytes, sizeof(observed)))
            goto mismatch;
    }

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
