/* SPDX-License-Identifier: GPL-2.0-only */
#define ARISC_HARDSYN 2
#define ARISC_INITIALIZED 2
#define ARISC_SET_VF_ROW 0x31
#define ARISC_TIMEOUT_MS 4000

struct kit_arisc_frame {
    volatile unsigned char state, attr, type, result;
    volatile void *next;
    void (*volatile handler)(void);
    void *volatile argument;
    volatile void *private;
    volatile unsigned int parameters[11];
};

enum kit_row_state {
    KIT_ROW_PENDING = 0,
    KIT_ROW_APPLIED,
    KIT_ROW_FAILED,
};

static void kit_apply_row(enum kit_row_state *state,
                          struct kit_arisc_frame *(*allocate)(unsigned int),
                          int (*send)(struct kit_arisc_frame *, unsigned int),
                          void (*release)(struct kit_arisc_frame *))
{
    struct kit_arisc_frame *frame;
    int result;

    if (*state != KIT_ROW_PENDING)
        return;
    *state = KIT_ROW_FAILED;
    frame = allocate(ARISC_HARDSYN);
    if (!frame)
        return;

    frame->type = ARISC_SET_VF_ROW;
    frame->result = 0;
    frame->handler = 0;
    frame->argument = 0;
    frame->parameters[0] = 1;
    frame->parameters[1] = 1344000000;
    frame->parameters[2] = 1400;
    frame->parameters[3] = 3;
    frame->parameters[4] = 0;
    frame->state = ARISC_INITIALIZED;
    result = send(frame, ARISC_TIMEOUT_MS);
    /* A failed transport may still leave the frame with the coprocessor. */
    if (result)
        return;
    if (!frame->result)
        *state = KIT_ROW_APPLIED;
    release(frame);
}
