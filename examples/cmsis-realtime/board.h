/* Include after a CMSIS-Core device header and the board's clock setup.
 * The caller provides a working free-running 32-bit cycle counter. */
#ifndef DEXTED_REALTIME_BOARD_H
#define DEXTED_REALTIME_BOARD_H
#include "meter.h"

typedef struct {
    stereo_audio audio;
    stereo_meter meter;
    uint32_t core_hz, p95_cycles, audio_bytes, measurement_bytes;
} stereo_run;

/* Allocate the run statically. A zero result means the whole run is invalid. */
static inline int stereo_measure_board(stereo_run *run, read_ticks cycles, uint32_t core_hz) {
    if (!run) return 0;
    uint32_t seeds[] = {17, 29};
    run->core_hz = core_hz;
    run->p95_cycles = 0;
    run->audio_bytes = sizeof(run->audio);
    run->measurement_bytes = sizeof(*run) - sizeof(run->audio);
    stereo_reset(&run->audio, &run->meter);
    for (unsigned i = 0; i < blocks; ++i) {
        stereo_fill(&run->audio, seeds);
        if (!stereo_step(&run->audio, &run->meter, cycles, core_hz)) return 0;
    }
    run->p95_cycles = stereo_p95(&run->meter);
    return run->p95_cycles != 0;
}
#endif
