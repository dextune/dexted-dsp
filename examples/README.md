# Practical Dexted DSP examples

Run these workflows against an installed checkout. Each guide records the library version actually used. The examples use public inputs and record their offline execution scope.

| Goal | Workflow |
| :-- | :-- |
| Measure a 10-band stereo EQ or 48-stage room filter and compare scalar Q31 builds | [Real-time Q31 and quality](cmsis-realtime/cmsis-realtime.md) |
| Verify an expected Q31 header and replay the linked scalar firmware | [Scalar CMSIS-DSP release](cmsis-scalar-release/cmsis-scalar-release.md) |
| Run 5 zero-dependency Before vs After demos (clipping, +33 dB Q15 SNR, -98 dB noise floor, mask leak, 48-section export) | [Runnable 5-example performance showcase](performance-showcase/performance-showcase.md) |
| Certify minimum-phase, group-delay ripple, Sturm tight masks, DF1 vs DF2 Q15 overflow witnesses & WCPG-gated CMSIS export | [Phase-delay, WCPG overflow & CMSIS gate](phase-wcpg-and-fdn/phase-wcpg-and-fdn.md) |
| Certify piecewise passband ripple and stopband attenuation masks (`dexted-dsp/mask/v1`) | [Piecewise filter mask verification](filter-mask-verification/filter-mask-verification.md) |
| Certify a 48-section room EQ and crossover cascade and export a 96-state DF2T header | [High-order 48-section room EQ](high-order-room-eq/high-order-room-eq.md) |
| Catch off-grid resonance, 96 kHz Q15 pole crowding, and +18.5 dB internal stage clipping, or export DF2T headers | [DSP quantization and ordering failures](dsp-quantization-failures/dsp-quantization-failures.md) |
| Check two distinct CamillaDSP channels and stage only the intended firmware header | [Verified deployment handoff](verified-deployment-handoff/verified-deployment-handoff.md) |
| See the same public EQ blocked in Q15 and executed in Q31, and correct a deployed stereo pipeline | [Verified headphone EQ rollout](verified-headphone-eq/verified-headphone-eq.md) |
| Verify your own SciPy SOS array and give a reviewer the proof | [Portable SOS proof](portable-sos-proof/portable-sos-proof.md) |
| Replace a sampled EQ release check with a verified decision | [Proof-gated EQ rollout](proof-gated-eq-rollout/proof-gated-eq-rollout.md) |
| Verify EQ headroom before applying a preset | [CamillaDSP headroom](camilladsp-headroom/camilladsp-headroom.md) |
| Catch changes introduced by a coefficient export | [miniDSP precision audit](minidsp-precision-audit/minidsp-precision-audit.md) |
| Hand a verified filter bundle to a separate reviewer | [WebRTC proof bundle](webrtc-proof-bundle/webrtc-proof-bundle.md) |

[Installed-package validation and retained benchmark runs](../validation/README.md).
