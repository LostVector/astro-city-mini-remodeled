/* SPDX-License-Identifier: GPL-2.0-only */
#include <linux/cpufreq.h>
#include <linux/sched.h>

#include "check-identity.h"
#include "kit-opp-row.h"

static int result;
module_param(result, int, 0444);

static int __init kit_opp_actuator_init(void)
{
    struct cpufreq_policy policy;
    bool launched_by_init;
    enum kit_row_state state = KIT_ROW_PENDING;

    BUILD_BUG_ON(sizeof(struct kit_arisc_frame) != 64);
    BUILD_BUG_ON(offsetof(struct kit_arisc_frame, parameters) != 20);
    rcu_read_lock();
    launched_by_init = task_pid_nr(current) == 1 ||
        task_pid_nr(rcu_dereference(current->real_parent)) == 1;
    rcu_read_unlock();
    if (!launched_by_init || !kit_identity_matches() ||
        cpufreq_get_policy(&policy, 0) || !policy.governor ||
        strcmp(policy.governor->name, "userspace") ||
        policy.min != 1200000 || policy.max != 1200000 ||
        cpufreq_get(0) != 1200000) {
        pr_warn("kit-opp-actuator: refused before mailbox allocation\n");
        return -ENODEV;
    }

    /* Keep these as indirect calls. GCC 4.9 folded away this path with
     * the original constant-address casts. */
    kit_apply_row(&state,
                  (struct kit_arisc_frame *(*)(unsigned int))
                  ACCESS_ONCE(kit_identity[1].address),
                  (int (*)(struct kit_arisc_frame *, unsigned int))
                  ACCESS_ONCE(kit_identity[2].address),
                  (void (*)(struct kit_arisc_frame *))
                  ACCESS_ONCE(kit_identity[3].address));
    result = state;
    if (state == KIT_ROW_APPLIED)
        pr_info("kit-opp-actuator: ARISC acknowledged row 1\n");
    else
        pr_warn("kit-opp-actuator: row update not confirmed; no retry this boot\n");

    /* Remain loaded even on error, so the update cannot be repeated. */
    return 0;
}

module_init(kit_opp_actuator_init);
MODULE_LICENSE("GPL");
MODULE_DESCRIPTION("PID 1 one-shot kit #31 1344 MHz operating-point update");
