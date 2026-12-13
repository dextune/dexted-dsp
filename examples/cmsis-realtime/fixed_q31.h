/* C11 adapter for a verified scalar Q31 header with the default symbol.
 * Reset and state layout are identical to dexted_eq_process. Compile the
 * adapter and the pinned CMSIS source with LTO to expose the fixed shift. */
#ifndef DEXTED_FIXED_Q31_H
#define DEXTED_FIXED_Q31_H
#include <selected.h>

_Static_assert(DEXTED_EQ_DEPLOYMENT_APPROVED &&
               _Generic(&dexted_eq_coeffs[0], const q31_t *: 1, default: 0),
               "expected an approved Q31 deployment");

#ifdef DEXTED_EQ_MVE_CHECK
#if !defined(__ARM_FEATURE_MVE) || !(__ARM_FEATURE_MVE & 1) || !defined(ARM_MATH_AUTOVECTORIZE)
#error "Use integer MVE and ARM_MATH_AUTOVECTORIZE to keep the scalar CMSIS kernel"
#endif
#include <arm_mve.h>
#endif

/* Input and output may be identical or disjoint. Validate the entire input
 * before changing either output or state, including the final partial vector. */
static inline int dexted_eq_process_fixed(dexted_eq_deployment *filter,
                                          const q31_t *input, q31_t *output,
                                          uint32_t count) {
    uint32_t i = 0;
#ifdef DEXTED_EQ_MVE_CHECK
    if (count >= 4) {
        int32x4_t low = vdupq_n_s32(INT32_MAX);
        int32x4_t high = vdupq_n_s32(INT32_MIN);
        for (; count - i >= 4; i += 4) {
            const int32x4_t x = vld1q_s32(input + i);
            low = vminq_s32(low, x);
            high = vmaxq_s32(high, x);
        }
        if (vminvq_s32(INT32_MAX, low) < DEXTED_EQ_INPUT_MIN ||
            vmaxvq_s32(INT32_MIN, high) > DEXTED_EQ_INPUT_MAX) return 0;
    }
#endif
    for (; i < count; ++i)
        if (input[i] < DEXTED_EQ_INPUT_MIN || input[i] > DEXTED_EQ_INPUT_MAX) return 0;
    if (!count) return 1;

    const arm_biquad_casd_df1_inst_q31 instance = {
        .numStages = DEXTED_EQ_NUM_STAGES, .pState = filter->state,
        .pCoeffs = dexted_eq_coeffs, .postShift = DEXTED_EQ_POST_SHIFT
    };
    arm_biquad_cascade_df1_q31(&instance, input, output, count);
    return 1;
}
#endif
