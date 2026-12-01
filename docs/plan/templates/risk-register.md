# Industrial transition risk register — initial analysis

| ID | Risk or observed trigger | Impact | Mitigation or stop criterion | Owner / WBS |
|---|---|---|---|---|
| R-01 | Oracle FAIL but producer CERTIFIED | Incorrect deployment approval | Stop release immediately; preserve counterexample; external review | Mathematics / M02,T01,R05 |
| R-02 | UNKNOWN collapsed to a boolean or rows omitted | Distorted accuracy or availability | Explicit status schema and full JSONL | QA / B01 |
| R-03 | Real coefficients or data rights unavailable | No industrial representativeness | G3 BLOCKED; no synthetic substitution | PM / S03,D03 |
| R-04 | 24 hours of data mistaken for a 24-hour soak | Operational defects missed | Separate monotonic wall-clock evidence | QA / T07 |
| R-05 | Shared sources leak into holdout | Overstated generalization | Split by product and session lineage | Data / D02 |
| R-06 | Proof parser or high-degree denial of service | OOM or service loss | Bounds and worker hard stop | Core / M04,A05 |
| R-07 | Native buffers not measured | Memory costs omitted | Isolated RSS and sanitizer | QA / B03 |
| R-08 | Filter state reset every block | Long-run output distortion | Deliberate reset as a negative control | Integration / T03 |
| R-09 | Export tampered after certification | Proof covers different coefficients | Final payload hash gate | Integration / A04 |
| R-10 | Poor conditioning after numeric polynomial conversion | Unfair comparison or distorted results | Section-preserving comparator | Mathematics / B02 |
| R-11 | Real audio or designs disclosed without authorization | Privacy, trade-secret or rights violations | Private storage, review and redaction | Data / D05,D06 |
| R-12 | Too few reviewers or reliance on self-rating | No independence | G6 BLOCKED; schedule reviewers early | PM / R05 |
| R-13 | Quietly weaken accuracy or scope to meet schedule | Product contract violation | G0 change control and version separation | PM / G01 |
| R-14 | Short dwell or insufficient tail for high Q | Resonance missed | Independent peak and settling criteria | Mathematics / T04 |
| R-15 | Green CI advertised as industrial certification | Trust and legal risk | Review claims and show actual gate status | Release / G02 |

Record dates, owners, mitigation state, residual risks and retest evidence. Not observed or not assessed is not resolved.
