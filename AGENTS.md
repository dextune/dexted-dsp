# Dexted DSP repository instructions

Use this file as the first project reference for each scheduled research run or repository change. It governs this checkout, not tool permissions or device configuration. Keep maintained documents, templates, benchmark reports and code comments in English; keep code, quotations, attribution and frozen evidence in their original form. Human progress messages may use the recipient's language.

## Where things go

| Path | Responsibility |
| --- | --- |
| `README.md`, `AGENTS.md` | Short public entry point and repository operating instructions. The README links the latest verified checkpoint and permanent evidence index. |
| `docs/` | English documentation organized by purpose: guides, benchmark interpretation, reference, product workflows, research, project maintenance, plans and legal notices. |
| `src/python/`, `src/cpp/` | Python package/build metadata and native C++/CMake, respectively. Group implementations by purpose; preserve public imports through narrowly scoped in-package compatibility. Keep conditional research in experimental modules. |
| `examples/` | Public runnable use cases and their tested library versions. |
| `dev/` | Group tests by computation, proofs, runtime and integration. Group maintainer tools by build, validation, documentation and benchmarks; keep examples and inactive GitHub references separate. |
| `benchmarks/` | Keep only its index README and role directories at the top level. Put executable harnesses, dependency lists, protocols and fixed inputs under their benchmark component or shared tooling. Archive paths stay in place. |
| `validation/` | Run archives, manifests and evidence index. Keep frozen observations immutable, including failures. |

Keep the root limited to the six role directories above and `README.md`, `AGENTS.md`, `LICENSE`, `.gitattributes`, and `.gitignore`. Place build metadata with its component and [citation metadata](docs/project/CITATION.cff) under project documentation. The existing GitHub composite action and workflow definitions are compatibility paths. Do not add root compatibility wrappers or generated files.

## Public examples and project versions

- Put each public use case in `examples/YYYYMMDD-title/`. Use an English lowercase kebab-case title; put its required guide at `title.md` using the exact same slug (not the literal filename `title.md`). Start the guide with the actual tested Dexted DSP library version; document inputs, use case, run commands, observed output, pass/fail boundaries and provenance. Update [the example index](examples/README.md). Leave development fixtures in `dev/examples/` and generated outputs outside the source tree.
- Begin at `0.01`. For each meaningful change, such as an API, behavior, performance, supported workflow or reproducible example addition, increment the version counter once per change set (`0.02`, `0.03`, …, `0.09`, `0.10`). This is a zero-padded integer counter, not decimal arithmetic. Typos, formatting and archival maintenance alone need no bump.
- In the same change, keep the Python runtime and CLI, Python build metadata, native CMake version, README version and citation metadata aligned. Add a changelog entry and test the version in a fresh install. Python package tools normalize `0.01` to `0.1`; treat these as the same project version and keep the zero-padded spelling in guides and the CLI. Do not rewrite historical example receipts, tagged data or benchmark evidence; bumping a version does not authorize publishing a distribution.

## Scheduled-run contract

1. Read the [research program](docs/plan/MATHEMATICS_FIRST_RESEARCH_PROGRAM.md), its [state ledger](docs/plan/MATHEMATICS_FIRST_RESEARCH_PROGRAM.json) and the [evidence index](validation/README.md). Record the hypothesis and decision rule, supported and unverified gates, source and fixture identities, comparator, and host constraints before execution.
2. Run scheduled builds, computations and tests only on the designated Dot VM. Do not use N100 or GitHub Actions for this program. Honor the exclusive VM-local lease and keep run state separate from other work. Never turn a missing capability, a skipped test or a conditional proof into a pass.
3. Store every completed test or measurement attempt under `validation/runs/<suite>/YYYYMMDD-HHMMSS-<slug>/`. For supported suites, reserve this folder with [the benchmark launcher](dev/tools/benchmark/run_evidence.py); direct runner outputs are for scratch or explicitly managed runs. Use the UTC start time, a 24-hour clock and lowercase hyphenated suite and slug. If a name collides, choose a distinct stable slug; never overwrite evidence or invent a time. Include `README.md` (decision, limits and exact reproduction commands), `manifest.json` (tested revision, UTC start, environment, tool/input/artifact hashes and actual process exits), and raw output/test logs. Record lock skips in the ledger rather than inventing a measured run. Keep sensitive or nonredistributable data out of the repository, with only a permissible hash or provenance pointer where needed.
4. Once testing finishes, update the short latest-verified-checkpoint section in the root README, the evidence index and the research ledger in the same change. Link the run report and raw evidence with stable repository-relative paths. Include failed or inconclusive results and distinguish new results from historical data, speed from correctness, and theorem evidence from actual application guarantees.
5. Check [testing guidance](docs/guides/TESTING.md) and [publication guidance](docs/project/RELEASING.md). Run the applicable test command and `python dev/tools/documentation/check_repository_layout.py`, `python dev/tools/documentation/check_links.py`, `python dev/tools/documentation/check_documentation.py`, and `git diff --check`. Verify new anchors and artifact hashes explicitly, and validate Python or CMake packaging when affected. Label checks that could not run. Publish only if authorized and compatible with the no-Actions requirement; do not alter repository-wide settings or treat disabled Actions as passing.
6. Preserve the accepted exact contracts, Crouzeix/Exact DFT research boundaries and working thresholds in the research program. Do not update the production Crouzeix constant or claim a result is certified on the strength of an experimental screen.
