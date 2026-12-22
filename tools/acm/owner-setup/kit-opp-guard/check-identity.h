/* SPDX-License-Identifier: GPL-2.0-only */
#include <linux/errno.h>
#include <linux/init.h>
#include <linux/kernel.h>
#include <linux/module.h>
#include <linux/string.h>
#include <linux/uaccess.h>
#include <linux/utsname.h>

#include "kit-identity.h"

static bool kit_identity_matches(void)
{
    unsigned int index;

    if (strcmp(init_uts_ns.name.release, "3.4.113") ||
        strcmp(init_uts_ns.name.version,
               "#31 SMP PREEMPT Fri Sep 9 01:42:43 UTC 2022"))
        return false;

    for (index = 0; index < ARRAY_SIZE(kit_identity); ++index) {
        unsigned char observed[sizeof(kit_identity[index].bytes)];

        if (probe_kernel_read(observed,
                              (const void *)kit_identity[index].address,
                              sizeof(observed)) ||
            memcmp(observed, kit_identity[index].bytes, sizeof(observed)))
            return false;
    }

    return true;
}
