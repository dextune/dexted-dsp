/* Portable C11 measurement of two independent scalar Q31 channels.
 * Include the independently verified header as selected.h. */
#ifndef DEXTED_REALTIME_METER_H
#define DEXTED_REALTIME_METER_H
#include <stdint.h>
#include <selected.h>
#if defined(DEXTED_EQ_MVE_CHECK) && !defined(DEXTED_EQ_FIXED_Q31)
#error "The MVE input check requires DEXTED_EQ_FIXED_Q31"
#endif
#ifdef DEXTED_EQ_FIXED_Q31
#include "fixed_q31.h"
#define DEXTED_STEREO_PROCESS dexted_eq_process_fixed
#else
#define DEXTED_STEREO_PROCESS dexted_eq_process
#endif

enum { frames = 64, channels = 2, sample_rate = 48000, blocks = 1024 };
_Static_assert(DEXTED_EQ_DEPLOYMENT_APPROVED && DEXTED_EQ_POST_SHIFT == 1 &&
               sizeof(dexted_eq_coeffs[0]) == 4, "expected an approved Q31 filter with postShift 1");
#ifdef DEXTED_EQ_ROOM_48
_Static_assert(DEXTED_EQ_NUM_STAGES == 48 && DEXTED_EQ_INPUT_MAX == 1073741824,
               "the room fixture requires 48 stages and a 1/2 FS cap");
#else
_Static_assert(DEXTED_EQ_NUM_STAGES == 10 && DEXTED_EQ_INPUT_MAX == 536870912,
               "the EQ fixture requires ten stages and a 1/4 FS cap");
#endif

typedef struct {
    dexted_eq_deployment eq[channels];
    q31_t input[channels][frames], output[channels][frames];
} stereo_audio;

typedef struct {
    uint32_t ticks[blocks], count, missed, maximum;
    uint64_t total;
} stereo_meter;

typedef uint32_t (*read_ticks)(void);

static inline void stereo_reset(stereo_audio *audio, stereo_meter *meter) {
    for (unsigned ch = 0; ch < channels; ch++) dexted_eq_reset(&audio->eq[ch]);
    meter->count = meter->missed = meter->maximum = 0;
    meter->total = 0;
}

/* Seed each channel separately. Prepare the block outside the timed region. */
static inline void stereo_fill(stereo_audio *audio, uint32_t seeds[channels]) {
    for (unsigned ch = 0; ch < channels; ch++)
        for (unsigned i = 0; i < frames; i++) {
            seeds[ch] = seeds[ch] * 1664525u + 1013904223u;
            audio->input[ch][i] = (int32_t)(seeds[ch] >> 2) - 536870912;
        }
}

/* A failed call invalidates the run. Reset both channels before retrying.
 * Counter subtraction is modulo 2^32. One block must take less than one wrap. */
static inline int stereo_step(stereo_audio *audio, stereo_meter *meter,
                              read_ticks now, uint32_t tick_hz) {
    if (!now || !tick_hz || meter->count >= blocks) return 0;
    const uint32_t start = now();
    for (unsigned ch = 0; ch < channels; ch++) {
        if (!DEXTED_STEREO_PROCESS(&audio->eq[ch], audio->input[ch], audio->output[ch], frames))
            return 0;
    }
    const uint32_t elapsed = now() - start;
    if (!elapsed) return 0;
    meter->ticks[meter->count++] = elapsed;
    meter->total += elapsed;
    if (elapsed > meter->maximum) meter->maximum = elapsed;
    if ((uint64_t)elapsed * sample_rate > (uint64_t)tick_hz * frames) meter->missed++;
    return 1;
}

/* Run after the last block, outside the measured path. Sorts ticks in place. */
static inline uint32_t stereo_p95(stereo_meter *meter) {
    if (meter->count != blocks) return 0;
    for (unsigned i = 1; i < blocks; ++i) {
        const uint32_t t = meter->ticks[i];
        unsigned j = i;
        while (j && meter->ticks[j-1] > t) {
            meter->ticks[j] = meter->ticks[j-1];
            --j;
        }
        meter->ticks[j] = t;
    }
    return meter->ticks[(blocks*95 + 99)/100 - 1];
}
#endif
