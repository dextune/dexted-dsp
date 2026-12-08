/* SPDX-License-Identifier: MIT */
#ifndef DEXTED_DSP_C_API_H
#define DEXTED_DSP_C_API_H
#include <stddef.h>
#include <stdint.h>
#if defined(_WIN32)
# if defined(DEXTED_DSP_BUILD)
#  define DEXTED_DSP_API __declspec(dllexport)
# else
#  define DEXTED_DSP_API __declspec(dllimport)
# endif
#else
# define DEXTED_DSP_API __attribute__((visibility("default")))
#endif
#ifdef __cplusplus
extern "C" {
#endif
/* Rows contain [b0,b1,b2,a1,a2], gamma is positive finite binary64.
   1=certified, 0=condition failed, -1=invalid, -2=internal/resource error.
   Batch callers own count*5 readable floats and count writable ints. */
DEXTED_DSP_API int dexted_dsp_biquad_f32(const float *coefficients, double gamma);
DEXTED_DSP_API void dexted_dsp_batch_f32(const float *rows, size_t count, double gamma, int *out);
/* Binary64 coefficient counterparts; no implicit conversion to binary32. */
DEXTED_DSP_API int dexted_dsp_biquad_f64(const double *coefficients, double gamma);
DEXTED_DSP_API void dexted_dsp_batch_f64(const double *rows, size_t count, double gamma, int *out);
/* Offline 1..32-section cascade, including exact integer Bernstein certificate
   predicate. This C ABI returns -3 for budget-limited UNKNOWN, never PASS.
   No serialized certificate is produced by the native predicate. */
DEXTED_DSP_API int dexted_dsp_cascade_f32(const float *rows, size_t count,
                                         double gamma, unsigned max_depth,
                                         size_t max_nodes);
DEXTED_DSP_API int dexted_dsp_cascade_f64(const double *rows, size_t count,
                                         double gamma, unsigned max_depth,
                                         size_t max_nodes);
/* A dyadic t interval [index/2^depth, (index+1)/2^depth], c=2t-1.
   index = (index_hi << 64) + index_lo; depth <= 128; reserved must be zero.
   The independent rational consumer accepts unordered complete covers.
   1=valid, 0=invalid proof, -1=invalid caller input/budget,
   -2=exception/allocation error, -3=verification resource limit. */
typedef struct dexted_dsp_dyadic_leaf {
    uint64_t index_hi;
    uint64_t index_lo;
    uint32_t depth;
    uint32_t reserved;
} dexted_dsp_dyadic_leaf;
enum {
    DEXTED_DSP_PROOF_ABI_VERSION = 1,
    DEXTED_DSP_PROOF_MAX_LEAVES = 50000,
    DEXTED_DSP_PROOF_DENOMINATOR_STABLE = 1,
    DEXTED_DSP_PROOF_DEGREE_KNOWN = 2,
    DEXTED_DSP_PROOF_COMPLETE = 4,
    DEXTED_DSP_PROOF_BUFFER_REQUIRED = -4
};
/* Set struct_size=sizeof(dexted_dsp_proof_info), abi_version=1 before calling.
   Only return 1 together with PROOF_COMPLETE denotes an exported full proof.
   On -4, required_leaves is a sizing hint and the leaf buffer is untouched.
   Every call recomputes from its immutable input; no cached state is retained.
   Inputs, info and leaf buffer must not overlap. */
typedef struct dexted_dsp_proof_info {
    uint32_t struct_size;
    uint32_t abi_version;
    int32_t math_status;
    uint32_t flags;
    uint32_t degree;
    uint32_t nodes;
    uint32_t max_depth;
    uint32_t reserved;
    uint64_t required_leaves;
} dexted_dsp_proof_info;
DEXTED_DSP_API int dexted_dsp_cascade_proof_f32(
    const float *rows, size_t count, double gamma, unsigned max_depth,
    size_t max_nodes, dexted_dsp_proof_info *info,
    dexted_dsp_dyadic_leaf *leaves, size_t capacity);
DEXTED_DSP_API int dexted_dsp_cascade_proof_f64(
    const double *rows, size_t count, double gamma, unsigned max_depth,
    size_t max_nodes, dexted_dsp_proof_info *info,
    dexted_dsp_dyadic_leaf *leaves, size_t capacity);
DEXTED_DSP_API int dexted_dsp_verify_cascade_cover_f32(
    const float *rows, size_t count, double gamma,
    const dexted_dsp_dyadic_leaf *leaves, size_t leaf_count,
    unsigned degree, size_t max_operations);
DEXTED_DSP_API int dexted_dsp_verify_cascade_cover_f64(
    const double *rows, size_t count, double gamma,
    const dexted_dsp_dyadic_leaf *leaves, size_t leaf_count,
    unsigned degree, size_t max_operations);

/* 1..64-section partitioned dyadic quadratic-Bernstein engine and independent
   rational cover verifier (parity with Python dexted-dsp/cascade-partitioned/v1).
   Returns 1=certified/valid, 0=failed/invalid, -1=invalid input, -2=error, -3=unknown. */
DEXTED_DSP_API int dexted_dsp_partitioned_f32(
    const float *rows, size_t count, double gamma, unsigned max_depth, size_t max_nodes);
DEXTED_DSP_API int dexted_dsp_partitioned_f64(
    const double *rows, size_t count, double gamma, unsigned max_depth, size_t max_nodes);
DEXTED_DSP_API int dexted_dsp_partitioned_proof_f32(
    const float *rows, size_t count, double gamma, unsigned max_depth,
    size_t max_nodes, dexted_dsp_proof_info *info,
    dexted_dsp_dyadic_leaf *leaves, size_t capacity);
DEXTED_DSP_API int dexted_dsp_partitioned_proof_f64(
    const double *rows, size_t count, double gamma, unsigned max_depth,
    size_t max_nodes, dexted_dsp_proof_info *info,
    dexted_dsp_dyadic_leaf *leaves, size_t capacity);
DEXTED_DSP_API int dexted_dsp_verify_partitioned_cover_f32(
    const float *rows, size_t count, double gamma,
    const dexted_dsp_dyadic_leaf *leaves, size_t leaf_count, size_t max_operations);
DEXTED_DSP_API int dexted_dsp_verify_partitioned_cover_f64(
    const double *rows, size_t count, double gamma,
    const dexted_dsp_dyadic_leaf *leaves, size_t leaf_count, size_t max_operations);

/* Certified outward-rounded [lower_bound, upper_bound] peak-gain enclosures
   for single biquads and 1..64-section cascades.
   status: 1=bounded, 2=budget_limited (valid enclosure), 0=unstable, -1=invalid, -2=error, -3=unbracketed. */
typedef struct dexted_dsp_peak_bounds {
    double lower_bound;
    double upper_bound;
    uint32_t refinements;
    int32_t status;
} dexted_dsp_peak_bounds;

DEXTED_DSP_API int dexted_dsp_biquad_peak_f32(
    const float *coefficients, unsigned precision_bits, dexted_dsp_peak_bounds *out);
DEXTED_DSP_API int dexted_dsp_biquad_peak_f64(
    const double *coefficients, unsigned precision_bits, dexted_dsp_peak_bounds *out);
DEXTED_DSP_API int dexted_dsp_cascade_peak_f32(
    const float *rows, size_t count, unsigned precision_bits,
    unsigned max_depth, size_t max_nodes, dexted_dsp_peak_bounds *out);
DEXTED_DSP_API int dexted_dsp_cascade_peak_f64(
    const double *rows, size_t count, unsigned precision_bits,
    unsigned max_depth, size_t max_nodes, dexted_dsp_peak_bounds *out);

/* 1..64-section frequency-band mask producer, Q64 outward cosine bracket,
   independent rational cover verifier (parity with Python dexted-dsp/mask/v1),
   and exact strict/weak minimum-phase predicate.
   Returns 1=certified/valid, 0=failed/invalid, -1=invalid input, -2=error, -3=unknown. */
typedef struct dexted_dsp_mask_band_spec {
    double low_hz;
    double high_hz;
    double sample_rate_hz;
    double min_gain;
    double max_gain;
    uint32_t has_min_gain;
    uint32_t has_max_gain;
} dexted_dsp_mask_band_spec;

typedef struct dexted_dsp_cosine_q64 {
    int32_t lo_sign;
    int32_t hi_sign;
    uint64_t lo_mag_hi;
    uint64_t lo_mag_lo;
    uint64_t hi_mag_hi;
    uint64_t hi_mag_lo;
} dexted_dsp_cosine_q64;

DEXTED_DSP_API int dexted_dsp_mask_band_f32(
    const float *rows, size_t count, const dexted_dsp_mask_band_spec *spec,
    unsigned max_depth, size_t max_nodes);
DEXTED_DSP_API int dexted_dsp_mask_band_f64(
    const double *rows, size_t count, const dexted_dsp_mask_band_spec *spec,
    unsigned max_depth, size_t max_nodes);
DEXTED_DSP_API int dexted_dsp_mask_band_proof_f32(
    const float *rows, size_t count, const dexted_dsp_mask_band_spec *spec,
    unsigned max_depth, size_t max_nodes, dexted_dsp_proof_info *info,
    dexted_dsp_cosine_q64 *bracket_out, dexted_dsp_dyadic_leaf *leaves, size_t capacity);
DEXTED_DSP_API int dexted_dsp_mask_band_proof_f64(
    const double *rows, size_t count, const dexted_dsp_mask_band_spec *spec,
    unsigned max_depth, size_t max_nodes, dexted_dsp_proof_info *info,
    dexted_dsp_cosine_q64 *bracket_out, dexted_dsp_dyadic_leaf *leaves, size_t capacity);
DEXTED_DSP_API int dexted_dsp_verify_mask_band_cover_f32(
    const float *rows, size_t count, const dexted_dsp_mask_band_spec *spec,
    const dexted_dsp_cosine_q64 *bracket, const dexted_dsp_dyadic_leaf *leaves,
    size_t leaf_count, size_t max_operations);
DEXTED_DSP_API int dexted_dsp_verify_mask_band_cover_f64(
    const double *rows, size_t count, const dexted_dsp_mask_band_spec *spec,
    const dexted_dsp_cosine_q64 *bracket, const dexted_dsp_dyadic_leaf *leaves,
    size_t leaf_count, size_t max_operations);
DEXTED_DSP_API int dexted_dsp_minimum_phase_f32(
    const float *rows, size_t count, int strict_mode);
DEXTED_DSP_API int dexted_dsp_minimum_phase_f64(
    const double *rows, size_t count, int strict_mode);

/* 1..64-section additive affine-over-quadratic group-delay producer, independent
   rational cover verifier (parity with Python dexted-dsp/phase-delay/v1), and
   certified outward cosine-to-Hz / biquad peak-Hz enclosures (U-03). */
#ifndef DEXTED_DSP_PHASE_DELAY_TYPES
#define DEXTED_DSP_PHASE_DELAY_TYPES
typedef struct dexted_dsp_delay_band_spec {
    double low_hz;
    double high_hz;
    double sample_rate_hz;
    double min_delay_samples;
    double max_delay_samples;
    double max_ripple_samples;
    uint32_t has_min_delay;
    uint32_t has_max_delay;
    uint32_t has_max_ripple;
} dexted_dsp_delay_band_spec;

typedef struct dexted_dsp_hz_enclosure {
    double low_hz;
    double high_hz;
    int32_t status;
} dexted_dsp_hz_enclosure;
#endif

DEXTED_DSP_API int dexted_dsp_delay_band_f32(
    const float *rows, size_t count, const dexted_dsp_delay_band_spec *spec,
    unsigned max_depth, size_t max_nodes);
DEXTED_DSP_API int dexted_dsp_delay_band_f64(
    const double *rows, size_t count, const dexted_dsp_delay_band_spec *spec,
    unsigned max_depth, size_t max_nodes);
DEXTED_DSP_API int dexted_dsp_delay_band_proof_f32(
    const float *rows, size_t count, const dexted_dsp_delay_band_spec *spec,
    unsigned max_depth, size_t max_nodes, dexted_dsp_proof_info *info,
    dexted_dsp_cosine_q64 *bracket_out, dexted_dsp_dyadic_leaf *leaves, size_t capacity);
DEXTED_DSP_API int dexted_dsp_delay_band_proof_f64(
    const double *rows, size_t count, const dexted_dsp_delay_band_spec *spec,
    unsigned max_depth, size_t max_nodes, dexted_dsp_proof_info *info,
    dexted_dsp_cosine_q64 *bracket_out, dexted_dsp_dyadic_leaf *leaves, size_t capacity);
DEXTED_DSP_API int dexted_dsp_verify_delay_band_cover_f32(
    const float *rows, size_t count, const dexted_dsp_delay_band_spec *spec,
    const dexted_dsp_cosine_q64 *bracket, const dexted_dsp_dyadic_leaf *leaves,
    size_t leaf_count, size_t max_operations);
DEXTED_DSP_API int dexted_dsp_verify_delay_band_cover_f64(
    const double *rows, size_t count, const dexted_dsp_delay_band_spec *spec,
    const dexted_dsp_cosine_q64 *bracket, const dexted_dsp_dyadic_leaf *leaves,
    size_t leaf_count, size_t max_operations);
DEXTED_DSP_API int dexted_dsp_cos_to_hz_enclosure(
    double cos_lo, double cos_hi, double sample_rate_hz, dexted_dsp_hz_enclosure *out);
DEXTED_DSP_API int dexted_dsp_biquad_peak_hz_f32(
    const float *coefficients, double sample_rate_hz, unsigned isolation_bits,
    dexted_dsp_hz_enclosure *out);
DEXTED_DSP_API int dexted_dsp_biquad_peak_hz_f64(
    const double *coefficients, double sample_rate_hz, unsigned isolation_bits,
    dexted_dsp_hz_enclosure *out);
#ifdef __cplusplus
}
#endif
#endif
