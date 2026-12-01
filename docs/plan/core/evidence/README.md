# Core engineering specification evidence

These checks validate only the **documents, quantitative contracts and work tracking**. They do not implement new core APIs, change core algorithms or execute the 192 long-run combinations.

- [Specification audit](audit.json): 18 CR requirements, 12 invariants, 42 CT cases and 24 CW tasks; agreement with parent goals and WBS; planned 24×8 matrix and 608 filter-hours; byte-consistent 10 analytic specifications.
- [Audit regression log](tests.log): 16 valid and tampered inspection cases for the audit tool, not DSP executions of CT-01–CT-42.
- [Parent plan audit](master-audit.json): regression audit of the parent plan and unchanged bootstrap evidence; the earlier 3-hour bootstrap remains `dexted_core_executed=false`.
- [Parent toolkit regression log](master-tooling-tests.log): 16 existing streaming generator/checker tests. The full 76-hour profile and qualification with Dexted core integration did not run.

New APIs, targets, real filter inventory, long-running core integration and external review remain PLANNED for this checkpoint. A local check does not establish a hosted CI pass.
