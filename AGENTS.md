# Dexted DSP repository instructions

Use this file as the first project reference for each scheduled research run or repository change. It governs this checkout, not tool permissions or device configuration. Keep maintained documents, templates, benchmark reports and code comments in English; keep code, quotations, attribution and frozen evidence in their original form. Human progress messages may use the recipient's language.

## Where things go

| Path | Responsibility |
| --- | --- |
| `README.md`, `AGENTS.md` | Short public entry point and repository operating instructions. The README links the latest verified checkpoint and permanent evidence index. |
| `docs/` | English documentation organized by purpose: guides, benchmark interpretation, reference, product workflows, research, project maintenance, plans and legal notices. |
| `src/dexted_dsp/`, `cpp/` | Python and native C++ production code. Keep unsupported or conditional mathematics in explicitly experimental modules or an isolated branch. |
| `dev/` | Python regression tests (`tests/`), executable integrations (`examples/`), maintainers’ utilities (`tools/`) and inactive GitHub reference files (`github/`). Keep third-party and known-truth fixtures clearly identified. |
| `benchmarks/` | Executable harnesses, protocols and fixed inputs. Do not put new timestamped results here. Existing named results remain linked in place. |
| `validation/` | Run archives, manifests and evidence index. Keep frozen observations immutable, including failures. |

Root exceptions are the license and citation (`LICENSE`, `CITATION.cff`), Python packaging (`pyproject.toml`, `MANIFEST.in`, `_dexted_build_backend.py`), the CMake entry point (`CMakeLists.txt`) and Git attributes/ignores (`.gitattributes`, `.gitignore`). Do not move these without checking packaging, discovery and consumer behavior. Keep generated builds, virtual environments and scratch files out of version control.

## Scheduled-run contract

1. Read the [research program](docs/plan/MATHEMATICS_FIRST_RESEARCH_PROGRAM.md), its [state ledger](docs/plan/MATHEMATICS_FIRST_RESEARCH_PROGRAM.json) and the [evidence index](validation/README.md). Record the hypothesis and decision rule, supported and unverified gates, source and fixture identities, comparator, and host constraints before execution.
2. Run scheduled builds, computations and tests only on the designated Dot VM. Do not use N100 or GitHub Actions for this program. Honor the exclusive VM-local lease and keep run state separate from other work. Never turn a missing capability, a skipped test or a conditional proof into a pass.
3. Store every completed test or measurement attempt under `validation/runs/<suite>/YYYYMMDD-HHMMSS-<slug>/`. Use the UTC start time, a 24-hour clock and lowercase hyphenated suite and slug. If a name collides, choose a distinct stable slug; never overwrite evidence or invent a time. Include `README.md` (decision, limits and exact reproduction commands), `manifest.json` (tested revision, UTC start, environment, tool/input/artifact hashes and actual process exits), and raw output/test logs. Record lock skips in the ledger rather than inventing a measured run. Keep sensitive or nonredistributable data out of the repository, with only a permissible hash or provenance pointer where needed.
4. Once testing finishes, update the short latest-verified-checkpoint section in the root README, the evidence index and the research ledger in the same change. Link the run report and raw evidence with stable repository-relative paths. Include failed or inconclusive results and distinguish new results from historical data, speed from correctness, and theorem evidence from actual application guarantees.
5. Check [testing guidance](docs/guides/TESTING.md) and [publication guidance](docs/project/RELEASING.md). Run the applicable test command and `python dev/tools/check_repository_layout.py`, `python dev/tools/check_links.py`, `python dev/tools/check_documentation.py`, and `git diff --check`. Verify new anchors and artifact hashes explicitly, and validate Python or CMake packaging when affected. Label checks that could not run. Publish only if authorized and compatible with the no-Actions requirement; do not alter repository-wide settings or treat disabled Actions as passing.
6. Preserve the accepted exact contracts, Crouzeix/Exact DFT research boundaries and working thresholds in the research program. Do not update the production Crouzeix constant or claim a result is certified on the strength of an experimental screen.
