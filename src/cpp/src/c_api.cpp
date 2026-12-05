// SPDX-License-Identifier: MIT
#include "dexted_dsp/c_api.h"
#include "dexted_dsp/biquad.hpp"
#include "dexted_dsp/cascade.hpp"
#include "dexted_dsp/verify.hpp"
#include "dexted_dsp/partitioned.hpp"
#include "dexted_dsp/peak.hpp"
extern "C" int dexted_dsp_biquad_f32(const float *row, double gamma) {
    try { return dexted_dsp::certify_biquad_f32(row, gamma); }
    catch (...) { return -2; }
}
extern "C" void dexted_dsp_batch_f32(const float *rows, size_t count, double gamma, int *out) {
    if (!out) return;
    if (!rows) { for (size_t i=0; i<count; ++i) out[i]=-1; return; }
    for (size_t i=0; i<count; ++i) out[i]=dexted_dsp_biquad_f32(rows+5*i, gamma);
}
extern "C" int dexted_dsp_cascade_f32(const float *rows, size_t count,
                                        double gamma, unsigned max_depth, size_t max_nodes) {
    try { return dexted_dsp::certify_cascade_f32(rows,count,gamma,max_depth,max_nodes); }
    catch (...) { return -2; }
}

extern "C" int dexted_dsp_biquad_f64(const double *row, double gamma) {
    try { return dexted_dsp::certify_biquad_f64(row, gamma); }
    catch (...) { return -2; }
}
extern "C" void dexted_dsp_batch_f64(const double *rows, size_t count, double gamma, int *out) {
    if (!out) return;
    if (!rows) { for (size_t i=0; i<count; ++i) out[i]=-1; return; }
    for (size_t i=0; i<count; ++i) out[i]=dexted_dsp_biquad_f64(rows+5*i, gamma);
}
extern "C" int dexted_dsp_cascade_f64(const double *rows, size_t count,
                                     double gamma, unsigned max_depth, size_t max_nodes) {
    try { return dexted_dsp::certify_cascade_f64(rows,count,gamma,max_depth,max_nodes); }
    catch (...) { return -2; }
}

extern "C" int dexted_dsp_verify_cascade_cover_f32(
    const float* rows, size_t count, double gamma,
    const dexted_dsp_dyadic_leaf* leaves, size_t leaf_count,
    unsigned degree, size_t max_operations) {
    try { return dexted_dsp::verify_cascade_cover_f32(rows,count,gamma,leaves,leaf_count,degree,max_operations); }
    catch (...) { return -2; }
}
extern "C" int dexted_dsp_verify_cascade_cover_f64(
    const double* rows, size_t count, double gamma,
    const dexted_dsp_dyadic_leaf* leaves, size_t leaf_count,
    unsigned degree, size_t max_operations) {
    try { return dexted_dsp::verify_cascade_cover_f64(rows,count,gamma,leaves,leaf_count,degree,max_operations); }
    catch (...) { return -2; }
}

namespace {
void reset_proof_info(dexted_dsp_proof_info* info,int status) noexcept {
    *info={sizeof(dexted_dsp_proof_info),DEXTED_DSP_PROOF_ABI_VERSION,status,0,0,0,0,0,0};
}
template<class Float> int export_cascade_proof(const Float* rows,size_t count,double gamma,
                                               unsigned max_depth,size_t max_nodes,
                                               dexted_dsp_proof_info* info,
                                               dexted_dsp_dyadic_leaf* leaves,size_t capacity) {
    if(!info || info->struct_size!=sizeof(dexted_dsp_proof_info) ||
       info->abi_version!=DEXTED_DSP_PROOF_ABI_VERSION) return -1;
    reset_proof_info(info,-1);
    if((!leaves && capacity) || capacity>DEXTED_DSP_PROOF_MAX_LEAVES) return -1;
    try {
        const auto proof=dexted_dsp::detail::produce_cascade(rows,count,gamma,max_depth,max_nodes);
        info->math_status=proof.status;
        info->flags=(proof.denominator_stable?DEXTED_DSP_PROOF_DENOMINATOR_STABLE:0) |
                    (proof.degree_known?DEXTED_DSP_PROOF_DEGREE_KNOWN:0);
        info->degree=proof.degree;
        info->nodes=proof.nodes;
        info->max_depth=proof.max_depth;
        if(proof.status!=1) return proof.status;
        info->required_leaves=proof.cover.size();
        if(capacity<proof.cover.size()) return DEXTED_DSP_PROOF_BUFFER_REQUIRED;
        // All operations that can fail precede writes into the caller's leaf buffer.
        for(size_t i=0;i<proof.cover.size();++i) leaves[i]=proof.cover[i];
        info->flags|=DEXTED_DSP_PROOF_COMPLETE;
        return 1;
    } catch(...) { reset_proof_info(info,-2);return -2; }
}
} // namespace
extern "C" int dexted_dsp_cascade_proof_f32(
    const float* rows,size_t count,double gamma,unsigned max_depth,size_t max_nodes,
    dexted_dsp_proof_info* info,dexted_dsp_dyadic_leaf* leaves,size_t capacity) {
    return export_cascade_proof(rows,count,gamma,max_depth,max_nodes,info,leaves,capacity);
}
extern "C" int dexted_dsp_cascade_proof_f64(
    const double* rows,size_t count,double gamma,unsigned max_depth,size_t max_nodes,
    dexted_dsp_proof_info* info,dexted_dsp_dyadic_leaf* leaves,size_t capacity) {
    return export_cascade_proof(rows,count,gamma,max_depth,max_nodes,info,leaves,capacity);
}

namespace {
template<class Float>
int export_partitioned_proof(
    const Float* rows, size_t count, double gamma, unsigned max_depth, size_t max_nodes,
    dexted_dsp_proof_info* info, dexted_dsp_dyadic_leaf* leaves, size_t capacity
) {
    if (!info || info->struct_size != sizeof(dexted_dsp_proof_info) ||
        info->abi_version != DEXTED_DSP_PROOF_ABI_VERSION) {
        return -1;
    }
    reset_proof_info(info, -1);
    if ((!leaves && capacity) || capacity > DEXTED_DSP_PROOF_MAX_LEAVES) return -1;
    try {
        const auto proof = dexted_dsp::partitioned_detail::produce_partitioned_cascade(
            rows, count, gamma, max_depth, max_nodes, true
        );
        info->math_status = proof.status;
        info->flags = (proof.denominator_stable ? DEXTED_DSP_PROOF_DENOMINATOR_STABLE : 0u) |
                      (proof.denominator_stable ? DEXTED_DSP_PROOF_DEGREE_KNOWN : 0u);
        info->degree = proof.denominator_stable ? static_cast<uint32_t>(2u * count) : 0u;
        info->nodes = proof.nodes;
        info->max_depth = proof.max_depth;
        if (proof.status != 1) return proof.status;
        info->required_leaves = proof.cover.size();
        if (capacity < proof.cover.size()) return DEXTED_DSP_PROOF_BUFFER_REQUIRED;
        for (size_t i = 0u; i < proof.cover.size(); ++i) leaves[i] = proof.cover[i];
        info->flags |= DEXTED_DSP_PROOF_COMPLETE;
        return 1;
    } catch (...) {
        reset_proof_info(info, -2);
        return -2;
    }
}
} // namespace

extern "C" int dexted_dsp_partitioned_f32(
    const float* rows, size_t count, double gamma, unsigned max_depth, size_t max_nodes) {
    try { return dexted_dsp::certify_partitioned_cascade_f32(rows, count, gamma, max_depth, max_nodes); }
    catch (...) { return -2; }
}
extern "C" int dexted_dsp_partitioned_f64(
    const double* rows, size_t count, double gamma, unsigned max_depth, size_t max_nodes) {
    try { return dexted_dsp::certify_partitioned_cascade_f64(rows, count, gamma, max_depth, max_nodes); }
    catch (...) { return -2; }
}
extern "C" int dexted_dsp_partitioned_proof_f32(
    const float* rows, size_t count, double gamma, unsigned max_depth, size_t max_nodes,
    dexted_dsp_proof_info* info, dexted_dsp_dyadic_leaf* leaves, size_t capacity) {
    return export_partitioned_proof(rows, count, gamma, max_depth, max_nodes, info, leaves, capacity);
}
extern "C" int dexted_dsp_partitioned_proof_f64(
    const double* rows, size_t count, double gamma, unsigned max_depth, size_t max_nodes,
    dexted_dsp_proof_info* info, dexted_dsp_dyadic_leaf* leaves, size_t capacity) {
    return export_partitioned_proof(rows, count, gamma, max_depth, max_nodes, info, leaves, capacity);
}
extern "C" int dexted_dsp_verify_partitioned_cover_f32(
    const float* rows, size_t count, double gamma,
    const dexted_dsp_dyadic_leaf* leaves, size_t leaf_count, size_t max_operations) {
    try { return dexted_dsp::verify_partitioned_cover_f32(rows, count, gamma, leaves, leaf_count, max_operations); }
    catch (...) { return -2; }
}
extern "C" int dexted_dsp_verify_partitioned_cover_f64(
    const double* rows, size_t count, double gamma,
    const dexted_dsp_dyadic_leaf* leaves, size_t leaf_count, size_t max_operations) {
    try { return dexted_dsp::verify_partitioned_cover_f64(rows, count, gamma, leaves, leaf_count, max_operations); }
    catch (...) { return -2; }
}
extern "C" int dexted_dsp_biquad_peak_f32(
    const float* coefficients, unsigned precision_bits, dexted_dsp_peak_bounds* out) {
    try { return dexted_dsp::bound_biquad_peak_f32(coefficients, precision_bits, out); }
    catch (...) { if (out) *out = {0.0, 0.0, 0u, -2}; return -2; }
}
extern "C" int dexted_dsp_biquad_peak_f64(
    const double* coefficients, unsigned precision_bits, dexted_dsp_peak_bounds* out) {
    try { return dexted_dsp::bound_biquad_peak_f64(coefficients, precision_bits, out); }
    catch (...) { if (out) *out = {0.0, 0.0, 0u, -2}; return -2; }
}
extern "C" int dexted_dsp_cascade_peak_f32(
    const float* rows, size_t count, unsigned precision_bits,
    unsigned max_depth, size_t max_nodes, dexted_dsp_peak_bounds* out) {
    try { return dexted_dsp::bound_cascade_peak_f32(rows, count, precision_bits, max_depth, max_nodes, out); }
    catch (...) { if (out) *out = {0.0, 0.0, 0u, -2}; return -2; }
}
extern "C" int dexted_dsp_cascade_peak_f64(
    const double* rows, size_t count, unsigned precision_bits,
    unsigned max_depth, size_t max_nodes, dexted_dsp_peak_bounds* out) {
    try { return dexted_dsp::bound_cascade_peak_f64(rows, count, precision_bits, max_depth, max_nodes, out); }
    catch (...) { if (out) *out = {0.0, 0.0, 0u, -2}; return -2; }
}
