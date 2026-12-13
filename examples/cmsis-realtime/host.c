#define _POSIX_C_SOURCE 200809L
#include <stdio.h>
#include <stdlib.h>
#include <time.h>
#include "board.h"

static stereo_audio audio;
static stereo_meter meter;
static uint32_t read_ns(void) {
    struct timespec ts;
    if (clock_gettime(CLOCK_MONOTONIC, &ts)) exit(2);
    return (uint32_t)((uint64_t)ts.tv_sec * 1000000000u + ts.tv_nsec);
}

/* Check exact deadlines and counter wrap independently of host scheduling. */
static uint32_t cursor;
static const uint32_t times[] = {UINT32_MAX-9, 54, 100, 165, 200, 200};
static uint32_t test_ticks(void) { return times[cursor++]; }

static uint32_t simulated_counter(void) {
    static uint32_t tick = UINT32_MAX - 1;
    tick += 64;
    return tick;
}

int main(void) {
    /* An injected timer only tests the board runner. Exclude it from host data. */
    static stereo_run simulated;
    if (!stereo_measure_board(&simulated, simulated_counter, sample_rate) ||
        simulated.p95_cycles != 64 || simulated.meter.missed ||
        simulated.meter.total != 64 * blocks) return 10;
    uint32_t seeds[] = {17, 29};
    stereo_reset(&audio, &meter);
    if (!stereo_step(&audio, &meter, test_ticks, sample_rate) || meter.maximum != 64 || meter.missed) return 3;
    if (!stereo_step(&audio, &meter, test_ticks, sample_rate) || meter.missed != 1) return 4;
    if (stereo_step(&audio, &meter, test_ticks, sample_rate)) return 5;
    stereo_reset(&audio, &meter);
    for (unsigned i = 0; i < blocks; ++i) {
        stereo_fill(&audio, seeds);
        if (!stereo_step(&audio, &meter, read_ns, 1000000000u)) return 6;
        if (fwrite(audio.output, sizeof(audio.output), 1, stdout) != 1) return 7;
        for (unsigned ch = 0; ch < channels; ++ch)
            if (fwrite(audio.eq[ch].state, sizeof(audio.eq[ch].state), 1, stdout) != 1) return 8;
    }
    if (fwrite(meter.ticks, sizeof(meter.ticks), 1, stdout) != 1) return 9;
    const uint32_t summary[] = {meter.missed, meter.maximum, stereo_p95(&meter),
        sizeof(audio.eq), sizeof(audio.input)+sizeof(audio.output), sizeof(audio), sizeof(meter),
        sizeof(dexted_eq_coeffs)};
    return fwrite(summary, sizeof(summary), 1, stdout) != 1;
}
