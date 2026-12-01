# 11. Official references, baseline source, and status

[Document home](README.md)

## 1. Baseline source and scope of verification

The plan starts from the then-private repository `dextune/dexted-dsp` and `main` commit `0a2c1c4e87fa868c166953e9527a3ac721fe01c3`. The source tree is `ae736013c0babab3c59297cbd9fb8e0627e9a1d3`. If HEAD changes during later implementation, regenerate the baseline inventory.

| Item checked | Baseline file or evidence | Interpretation at baseline |
|---|---|---|
| Maturity and unmet gates | [implementation-status](../product/implementation-status.md) | Research alpha; real data and external review are incomplete |
| Mathematical contract | [cascade.py](../../src/python/dexted_dsp/filters/cascade.py) | Up to 32 SOS; exact Bernstein sufficient condition; UNKNOWN is possible |
| Competitor pilot | [run.py](../../benchmarks/competitive/runners/run.py) | Calls SciPy and control; needs to preserve UNKNOWN rather than collapsing it to a boolean |
| Measured evidence | [Frozen JSON](../../benchmarks/competitive/results/run-20261008.json) | 9 selected synthetic cases, 30 repetitions, not field prevalence |
| API scope | [inspection](../product/inspection.md) | Certifies the represented coefficients; runtime roundoff is separate |
| Existing host CI | Actions run `37731767577` on main | completed/success when checked |
| Existing competitive CI | Actions run `37731767584` on main | completed/success when checked |

Those CI runs concern baseline source before publication of the plan. Check separately whether a new plan commit succeeded and whether its CI finished. Prior CI success is not evidence that the new long-duration, real-data, or soak work has run.

Distinguish the 1,200 EQ reference-only calculations from the comparison of 64 cases against the actual producer. Computing 1,200 reference answers is not the same as validating the library on all 1,200 cases. The 270 timing repetitions across the existing 9 cases are not 270 independent coefficient cases either.

## 2. Official external references, accessed 2026-10-08

The external documents support technical details at the specific URLs and versions below. Target figures, schedules, and sample counts are project proposals, not standards guaranteed by these organizations. The references do not establish automatic legal or safety compliance.

### S01

**Official SciPy documentation: `signal.freqz_sos`**

https://docs.scipy.org/doc/scipy/reference/generated/scipy.signal.freqz_sos.html

This documents numerical frequency response for SOS coefficients, including units, endpoints, and representation of the specified frequencies. The page reviewed was for SciPy 1.18.0, but the existing benchmark and this bootstrap are pinned to 1.17.0. Do not mix versions and label them all “latest.”

### S02

**Official SciPy documentation: `signal.sosfilt`**

https://docs.scipy.org/doc/scipy/reference/generated/scipy.signal.sosfilt.html

This documents SOS-based IIR processing, initial state `zi`, final state `zf`, and the transposed direct-form II implementation. Applying the same function to two block partitions is a state regression test, not an independent mathematical oracle.

### S03

**Official python-control documentation: `frequency_response`**

https://python-control.readthedocs.io/en/latest/generated/control.frequency_response.html

This documents discrete-time `G(exp(j*omega*dt))`, input in rad/s, and the meaning of response magnitude. It supports distinguishing numerical estimates from Dexted proofs rather than comparing them as functionally equivalent.

### S04

**SymPy polynomial reference**

https://docs.sympy.org/latest/modules/polys/reference.html

This is the API reference for exact polynomial domains and root-counting and isolation tools. Calling a particular root solver does not formally verify the project. Assess oracle resource exhaustion and review the independent implementation.

### S05

**OpenSLR MUSAN / SLR17**

https://www.openslr.org/17/

This corpus contains music, speech, and noise. The official page lists CC BY 4.0, making the corpus a candidate data source. While writing the plan, no files were downloaded and no derivative material was distributed under any permissions. Recheck individual metadata, attribution, and the scope of source licenses during acquisition.

### S06

**OpenSLR LibriSpeech / SLR12**

https://www.openslr.org/12/

The official page describes a read-speech corpus and lists CC BY 4.0. Concatenating segmented speech produces a derived composite, not a new continuous field recording. It is also a different kind of data from industrial filter coefficients.

### S07

**NIST SP 800-218, SSDF v1.1 (2022 final)**

https://csrc.nist.gov/pubs/sp/800/218/final

Use this as a reference for secure development, protection, verification, and vulnerability response processes. This does not imply NIST certification or legal compliance. Before adopting it in an organization, review current supporting publications and organizational requirements.

### S08

**SLSA specification v1.2**

https://slsa.dev/spec/v1.2/

This supplies a framework for source/build provenance and graduated supply-chain assurance. v1.2 was marked approved when reviewed. Assess any actual level only after verifying the builder, permissions, and attestations. This document does not claim any level achieved.

### S09

**Official PyPI Trusted Publishers documentation**

https://docs.pypi.org/trusted-publishers/

This describes publishing with short-lived OIDC-backed credentials. Actual publisher configuration, namespace, and permission approval are separate work. Nothing here automatically authorizes a public release.

### S10

**W3C Audio EQ Cookbook, 2021 Working Group Note**

https://www.w3.org/TR/2021/NOTE-audio-eq-cookbook-20210608/

This is a reference for audio biquad design formulas. Coefficients generated from them are synthetic data derived from standard design formulas, not field exports. Do not suggest that the W3C endorses Dexted.

## 3. Claims and their evidence

Keep current facts, tools introduced with this plan, actual run results, and future requirements distinct in each document. Do not call unsupported figures `measured`, `certified`, or `industry-proven`. In particular, 3,000 real product coefficient cases, 20 real records, the full 76h run, 24/72h soaks, and external reviewer sign-off remain uncompleted targets.

A reference URL does not mean the data has been obtained. Acquisition must record content hashes, license review, preservation of originals, and transformation recipes. Pin documentation URLs and dependency versions together for reproducibility.
