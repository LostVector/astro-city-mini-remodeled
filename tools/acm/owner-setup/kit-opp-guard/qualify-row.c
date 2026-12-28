/* SPDX-License-Identifier: GPL-2.0-only */
#include <assert.h>
#include <stddef.h>
#include <string.h>

#include "kit-opp-row.h"

static struct kit_arisc_frame mailbox;
static unsigned sends, releases;
static int scenario;

static struct kit_arisc_frame *allocate(unsigned attribute)
{
    assert(attribute == ARISC_HARDSYN);
    memset(&mailbox, 0, sizeof(mailbox));
    mailbox.attr = attribute;
    return &mailbox;
}

static int send(struct kit_arisc_frame *frame, unsigned timeout)
{
    static const unsigned expected[] = {1, 1344000000, 1400, 3, 0};

    assert(sizeof(*frame) == 64);
    assert(offsetof(struct kit_arisc_frame, parameters) == 20);
    assert(timeout == 4000 && frame->state == 2 && frame->attr == 2);
    assert(frame->type == 0x31 && !frame->handler && !frame->argument);
    for (unsigned i = 0; i < sizeof(expected) / sizeof(expected[0]); ++i)
        assert(frame->parameters[i] == expected[i]);
    ++sends;
    if (scenario >= 2)
        return -110;
    frame->result = scenario == 1;
    return 0;
}

static void release(struct kit_arisc_frame *frame)
{
    assert(frame == &mailbox);
    ++releases;
}

int main(void)
{
    for (scenario = 0; scenario < 4; ++scenario) {
        enum kit_row_state state = KIT_ROW_PENDING;

        sends = releases = 0;
        kit_apply_row(&state, allocate, send, release);
        if (scenario == 3)
            mailbox.result = 0; /* Firmware replies after the timeout. */
        kit_apply_row(&state, allocate, send, release);
        assert(sends == 1);
        assert(releases == (scenario < 2));
        assert(state == (scenario ? KIT_ROW_FAILED : KIT_ROW_APPLIED));
    }
    return 0;
}
