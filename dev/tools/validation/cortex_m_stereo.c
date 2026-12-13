/* Bare-metal test payload, compiled with the existing vector and semihosting
 * startup code. The same M55 ELF runs under QEMU and the Corstone-300 FVP. */
#include "selected.h"
#ifdef DEXTED_EQ_FIXED_Q31
#include "fixed_q31.h"
#define PROCESS dexted_eq_process_fixed
#else
#define PROCESS dexted_eq_process
#endif

enum { FRAMES = 64, CHANNELS = 2, BLOCKS = 1024 };
_Static_assert(sizeof(q31_t) == 4, "Q31 requires signed 32-bit samples");
#define SYSTICK ((volatile uint32_t *)0xE000E010UL)
#define RELOAD 0x00ffffffu

static struct {
    dexted_eq_deployment eq[CHANNELS];
    q31_t input[CHANNELS][FRAMES];
    q31_t output[CHANNELS][FRAMES];
} audio;

static uint32_t ticks[BLOCKS];
static struct {
    q31_t output[CHANNELS][FRAMES];
    q31_t state[CHANNELS][DEXTED_EQ_STATE_LEN];
} record;

#ifdef DEXTED_EQ_FIXED_Q31
/* Untimed checks on the target. Exercise every vector tail, both limits,
 * a running state, in-place processing and rejection before any write. */
static __attribute__((noinline)) int check_adapter(void) {
    dexted_eq_deployment *ref = &audio.eq[0], *test = &audio.eq[1];
    q31_t *original = audio.input[0], *buf = audio.input[1], *out = audio.output[0];
    dexted_eq_reset(ref);
    dexted_eq_reset(test);
    for (unsigned n = 0; n <= FRAMES; ++n) {
        for (unsigned i = 0; i < FRAMES; ++i)
            original[i] = buf[i] = (i & 1) ? DEXTED_EQ_INPUT_MIN : DEXTED_EQ_INPUT_MAX;
        if (!dexted_eq_process(ref, original, out, n) || !PROCESS(test, buf, buf, n)) return 0;
        for (unsigned i = 0; i < FRAMES; ++i)
            if (buf[i] != (i < n ? out[i] : original[i])) return 0;
        for (unsigned i = 0; i < DEXTED_EQ_STATE_LEN; ++i)
            if (ref->state[i] != test->state[i]) return 0;
    }
    for (unsigned k = 0; k < FRAMES; ++k) {
        for (unsigned sign = 0; sign < 2; ++sign) {
            const q31_t prev = original[k];
            original[k] = sign ? DEXTED_EQ_INPUT_MAX + 1 : DEXTED_EQ_INPUT_MIN - 1;
            for (unsigned i = 0; i < FRAMES; ++i) buf[i] = 13;
            if (PROCESS(test, original, buf, FRAMES) || PROCESS(test, original, buf, k + 1)) return 0;
            for (unsigned i = 0; i < FRAMES; ++i) if (buf[i] != 13) return 0;
            for (unsigned i = 0; i < DEXTED_EQ_STATE_LEN; ++i)
                if (ref->state[i] != test->state[i]) return 0;
            original[k] = prev;
        }
    }
    return 1;
}
#endif

static int capture(void) {
    const uintptr_t open_args[] = {(uintptr_t)"capture.bin", 5, sizeof("capture.bin") - 1};
    int fd = semihost(1, open_args);
    if (fd < 0) return 1;
    const uintptr_t write_args[] = {(uintptr_t)fd, (uintptr_t)&record, sizeof(record)};
    const uintptr_t time_args[] = {(uintptr_t)fd, (uintptr_t)ticks, sizeof(ticks)};
    uint32_t seeds[CHANNELS] = {17, 29};
    for (unsigned ch = 0; ch < CHANNELS; ++ch) dexted_eq_reset(&audio.eq[ch]);

    /* Down-counter on the processor clock, interrupt disabled. */
    SYSTICK[0] = 0;
    SYSTICK[1] = RELOAD;
    SYSTICK[2] = 0;
    SYSTICK[0] = 5;
    for (unsigned b = 0; b < BLOCKS; ++b) {
        for (unsigned ch = 0; ch < CHANNELS; ++ch) {
            for (unsigned i = 0; i < FRAMES; ++i) {
                seeds[ch] = seeds[ch] * 1664525u + 1013904223u;
                audio.input[ch][i] = (int32_t)(seeds[ch] >> 2) - 536870912;
            }
        }
        SYSTICK[2] = 0;
        for (unsigned spin = 0; !SYSTICK[2]; ++spin) if (spin == 10000) return 2;
        (void)SYSTICK[0];
        uint32_t first = SYSTICK[2];
        __asm__ volatile(".global region_begin\nregion_begin: nop" ::: "memory");
        for (unsigned ch = 0; ch < CHANNELS; ++ch) {
            if (!PROCESS(&audio.eq[ch], audio.input[ch], audio.output[ch], FRAMES)) return 3;
        }
        __asm__ volatile(".global region_end\nregion_end: nop" ::: "memory");
        uint32_t last = SYSTICK[2];
        if ((SYSTICK[0] & (1u << 16)) || last >= first) return 4;
        ticks[b] = first - last;
        for (unsigned ch = 0; ch < CHANNELS; ++ch) {
            for (unsigned i = 0; i < FRAMES; ++i) record.output[ch][i] = audio.output[ch][i];
            for (unsigned i = 0; i < DEXTED_EQ_STATE_LEN; ++i)
                record.state[ch][i] = audio.eq[ch].state[i];
        }
        if (semihost(5, write_args)) return 5;
    }
    SYSTICK[0] = 0;
    if (semihost(5, time_args)) return 6;
    return semihost(2, &fd) ? 7 : 0;
}

void reset_handler(void) {
#ifdef DEXTED_EQ_MVE_CHECK
    /* Enable CP10 and CP11 before entering code that can use MVE. */
    *(volatile uint32_t *)0xE000ED88UL |= 0xFu << 20;
    __asm__ volatile("dsb\nisb" ::: "memory");
#endif
    int result = capture();
#ifdef DEXTED_EQ_FIXED_Q31
    if (!result && !check_adapter()) result = 8;
#endif
    semihost(4, result ? "FAIL stereo capture\n" : "PASS stereo capture\n");
    const uint32_t status[] = {0x20026, result};
    semihost(0x20, status);
    for (;;) {}
}
