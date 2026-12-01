# Dexted DSP 0.01 public example smoke test

Built an sdist and a wheel from that sdist, installed the wheel offline into a clean Linux venv, and ran the three workflows from outside the checkout with no source import path. CLI and Python import report 0.01; Python distribution metadata reports the PEP 440-normalized 0.1.

| Workflow | Observed |
| :-- | :-- |
| CamillaDSP | Cap 1.125 generates and rechecks a proof. Cap 1.0 returns exit 1; reusing the 1.125 proof against 1.0 also returns exit 1. |
| miniDSP | Reference and optimized coefficient exports pass and recheck. The ordinary rounding fails with exit 1. |
| WebRTC | A local artifact bundle is created and reverified. The wrong digest is refused and deployment permission remains false. |

Python regression suite: 476 run, 445 passed, 31 skipped. The CMake version declaration configured standalone and reported 0.01. Full native configuration could not proceed because Boost headers were unavailable; native build and CTest were not run. No upstream audio engine, playback hardware, GitHub Actions or public package upload was used.

[Example instructions and fixtures](../../../../examples/README.md) · [Raw smoke outcomes](outcomes.json) · [Hashes and process results](manifest.json).
