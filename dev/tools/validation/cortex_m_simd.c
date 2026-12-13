/* Differential test only. fixture.h supplies raw scalar test vectors.
 * No approved deployment wrapper or certificate applies to these kernels. */
#include <arm_math.h>
#include "fixture.h"
#if defined(TEST_MVE)
#if !defined(ARM_MATH_MVEI) || defined(ARM_MATH_AUTOVECTORIZE)
#error "Expected the upstream Helium kernel"
#endif
#elif !defined(ARM_MATH_DSP) || defined(ARM_MATH_MVEI)
#error "Expected the packed DSP kernel"
#endif

/* The upstream MVE prologue reads two samples before the logical start.
 * Keep both ends of input and in-place intermediate output in each array. */
enum { PAD = 8, WIDTH = FRAMES + 2 * PAD, HISTORY = 4 * STAGES };
static _Alignas(16) sample_t source[WIDTH], dest[WIDTH];
static sample_t state[2][HISTORY];
static sample_t capture[2 * (FRAMES + HISTORY)];

static __attribute__((noinline)) int run(void) {
    const uintptr_t open_args[] = {(uintptr_t)"simd.bin", 5, sizeof("simd.bin") - 1};
    int fd = semihost(1, open_args);
    if (fd < 0) return 1;
    const uintptr_t args[] = {(uintptr_t)fd, (uintptr_t)capture, sizeof(capture)};
    uint32_t seeds[2] = {17, 29};
    for (unsigned i = 0; i < WIDTH; ++i) source[i] = dest[i] = 117;
    for (unsigned ch = 0; ch < 2; ++ch)
        for (unsigned i = 0; i < HISTORY; ++i) state[ch][i] = 0;
    for (unsigned b = 0; b < BLOCKS; ++b) {
        for (unsigned ch = 0; ch < 2; ++ch) {
            for (unsigned i = 0; i < FRAMES; ++i) {
                seeds[ch] = seeds[ch] * 1664525u + 1013904223u;
                source[PAD+i] = (int32_t)(seeds[ch] >> RNG_SHIFT) - RNG_BIAS;
            }
#ifdef TEST_Q15
            if (!b) {
                source[PAD] = INPUT_LOW;
                source[PAD+1] = INPUT_HIGH;
            }
#endif
#ifdef TEST_BOUNDARY
            /* (-4) * (2^29 + 1) is four counts below a Q31 boundary. */
            if (!b) source[PAD] = -4;
#endif
            const instance_t instance = {
                .numStages = STAGES, .pCoeffs = taps, .pState = state[ch], .postShift = POST_SHIFT
            };
            kernel(&instance, source + PAD, dest + PAD, FRAMES);
            for (unsigned i = 0; i < PAD; ++i)
                if (dest[i] != 117 || dest[PAD + FRAMES + i] != 117) return 2;
            for (unsigned i = 0; i < FRAMES; ++i) capture[ch*FRAMES + i] = dest[PAD+i];
            for (unsigned i = 0; i < HISTORY; ++i)
                capture[2*FRAMES + ch*HISTORY + i] = state[ch][i];
        }
        if (semihost(5, args)) return 3;
    }
    return semihost(2, &fd) ? 4 : 0;
}

void reset_handler(void) {
#ifdef TEST_MVE
    *(volatile uint32_t *)0xE000ED88UL |= 0xFu << 20;
    __asm__ volatile("dsb\nisb" ::: "memory");
#endif
    int code = run();
    semihost(4, code ? "FAILED capture\n" : "SIMD capture complete\n");
    const uint32_t status[] = {0x20026, code};
    semihost(0x20, status);
    for (;;) {}
}
