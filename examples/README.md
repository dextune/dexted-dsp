# Practical Dexted DSP examples

Run these workflows against an installed checkout. Each guide records the library version actually used. The examples use public inputs and record their offline execution scope.

| Goal | Workflow |
| :-- | :-- |
| Catch off-grid resonance, 96 kHz Q15 pole crowding, and +18.5 dB internal stage clipping, or export DF2T headers | [DSP quantization and ordering failures](20261206-dsp-quantization-failures/dsp-quantization-failures.md) |
| Check two distinct CamillaDSP channels and stage only the intended firmware header | [Verified deployment handoff](20261203-verified-deployment-handoff/verified-deployment-handoff.md) |
| See the same public EQ blocked in Q15 and executed in Q31, and correct a deployed stereo pipeline | [Verified headphone EQ rollout](20261203-verified-headphone-eq/verified-headphone-eq.md) |
| Verify your own SciPy SOS array and give a reviewer the proof | [Portable SOS proof](20261203-portable-sos-proof/portable-sos-proof.md) |
| Replace a sampled EQ release check with a verified decision | [Proof-gated EQ rollout](20261203-proof-gated-eq-rollout/proof-gated-eq-rollout.md) |
| Verify EQ headroom before applying a preset | [CamillaDSP headroom](20261201-camilladsp-headroom/camilladsp-headroom.md) |
| Catch changes introduced by a coefficient export | [miniDSP precision audit](20261201-minidsp-precision-audit/minidsp-precision-audit.md) |
| Hand a verified filter bundle to a separate reviewer | [WebRTC proof bundle](20261201-webrtc-proof-bundle/webrtc-proof-bundle.md) |

[Installed-package validation and retained benchmark runs](../validation/README.md).
