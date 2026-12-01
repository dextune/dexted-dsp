# 07. Security, supply chain, releases, and long-term operations

[Plan home](README.md) · [Architecture](03_ARCHITECTURE_AND_API.md)

## 1. Threat model

Treat JSON coefficients, certificates, data paths, archives, and customer metadata as untrusted. An attacker might exhaust CPU or memory with large integers, covers, or deep JSON; substitute a deployed file for the certified one; mislead reviewers through displayed report values; or manipulate a dependency or workflow to distribute an incorrect wheel. A single hash does not address all these threats.

| Risk | Preventive or detective control | Release-blocking tests |
|---|---|---|
| Parser resource exhaustion | Bound bytes, nesting, arrays, and integer-string length; reject early | Oversized or deeply nested JSON and infinite iterables |
| Algorithmic denial of service | Worker timeout, RSS cap, and node and depth limits | Near-boundary, high-order, and invalid inputs |
| Forged or stale proof | Bind external inputs, use a strict consumer, and reject unsupported schemas | Mutate coefficients, limits, covers, and precision |
| TOCTOU | Rehash the final deployment payload and use immutable artifacts | Substitute coefficients after certification |
| Archive or path issues | Block traversal and unsafe symlinks; enforce decompression limits | `../`, absolute paths, and extreme compression ratios |
| Supply-chain changes | Pin workflows, grant least privilege, and retain artifact provenance | Block installation of artifacts from the wrong commit or build |
| Customer-data exposure | Default to offline operation; redact and restrict storage by role | Check that logs do not expose real audio or proprietary designs |

## 2. Secure design principles

Keep the default library and verification paths offline. Acquire external corpora only through a separate acquisition command and with user approval. Do not start downloads automatically through an installation hook or unit test.

Handle all exceptions within the C API boundary and check buffer lengths, nulls, and count overflow. The supported Python path must reject inputs that can produce unbounded memory consumption. Classify internal invariant failures separately from bad user input.

Do not pick replacement coefficients automatically after certification fails. A deployment policy may allow the last known good configuration or manual approval, but the customer must authorize that policy explicitly. Failing closed does not guarantee uninterrupted service.

## 3. Development and review controls

Use NIST SSDF practices to guide requirements, protection of code, verification, and vulnerability response responsibilities ([S07](11_SOURCES_AND_BASELINE.md#s07)). This is not a claim of NIST certification.

Require distinct mathematical and code reviews for changes to the core predicate or verifier. Review lock-file, dependency, schema, and workflow changes as well. Leave historical benchmark source and raw evidence unchanged, or introduce a clearly identified new version. A documentation-only change must not alter code hashes.

Branch protection, required checks, and release-environment approvals are proposed controls, not changes to GitHub settings made by this document. Record explicit repository-owner authorization for administrative actions. Do not label unsigned commits as signed.

## 4. Packaging and support matrix

State the Python baseline for each release and compare the declared `Python>=3.10` compatibility with the actual combinations tested. Do not add an untested version to the support matrix just because it was released. Distinguish native artifacts by OS, architecture, compiler, and runtime library.

Verify a clean consumer outside the source tree so it imports only the installed wheel. Rebuild a wheel from the sdist and test the install/export CMake consumer, the same f32 fixtures, and migration of older certificates. An editable install alone does not validate release packaging. Check the package manifest so large test recordings, customer data, and hundreds of megabytes of evidence are not shipped unintentionally.

## 5. Supply-chain and provenance evidence

Attach the commit and tree SHA, source-archive checksum, wheel and native checksums, dependency locks, compiler and build flags, SBOM, license notice, test results, and a signing or provenance-verification method to each release. Use SLSA 1.2 as guidance for source and build provenance, but do not claim a level without an audit ([S08](11_SOURCES_AND_BASELINE.md#s08)).

Public PyPI distribution requires a separate approval after checking the owner, namespace, legal notices, and support policy. Trusted Publishing and OIDC are options for using a CI identity in place of a manual long-lived token ([S09](11_SOURCES_AND_BASELINE.md#s09)). Verify actual setup and security suitability. Writing this plan does not publish to PyPI or change repository visibility.

## 6. Versions, compatibility, and support

Before v1.0, document which public APIs and certificate schemas are stable. Make breaking changes through a major version or an explicit certificate migration. A minor release must not change the meaning of an existing proof. Distinguish the mathematics of an old certificate from whether a particular implementation had a defect.

The proposed stable line starts with 12 months of support, subject to staffing review. Proposed security and correctness response targets: stop releases and assess advisory publication as soon as a critical false certification is known; triage within 1 business day; prioritize the reproduction, workaround, and customer impact. Do not promise to fix every defect completely within 24 hours.

## 7. Incident response and rollback

1. Assign a reproduced false certification an incident ID and identify and lock the releases and input families that might be affected.
2. Suspend new deployment approvals for the affected version or policy. Do not attach original customer data to a public issue.
3. Identify affected certificates by input hash and producer build, then provide a plan to revalidate them.
4. Roll back to the last verified safe release or switch to manual review. Do not select an older version of uncertain safety automatically.
5. Require a counterexample, root cause, changes to proof obligations, and independent reviewer confirmation for the fix.
6. Complete regression, packaging, long-running, and operational tests for the fix, then record the release note and revocation advisory.

Deleting the number from a README does not close an incident. Keep the original evidence alongside a correction.

## 8. Data retention and privacy

For synthetic raw observations, preserve the release manifest, generator, environment, and input SHA even when the input can be regenerated. For real data, honor contractual retention periods, access controls, and deletion requests; publish only de-identified summaries. When external reproducers have limited access, explain exactly what they can verify and what they cannot.

Expiring GitHub Actions artifacts are not permanent evidence storage. Preserve release evidence separately in content-addressed or approved durable storage and check integrity periodically. Include permission recovery for the repository, account, and publishing workflow in the runbook.

## 9. Minimum deliverables for operational approval

Provide a support matrix, threat model, vulnerability contact, incident template, dependency and license audit, clean-install report, native ABI report, atomic gate test, rollback drill, source and binary provenance, and an owner-approval record. Leave any still-planned item visibly incomplete in the release checklist.
