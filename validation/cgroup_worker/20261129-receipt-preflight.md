# Receipt fault injection preflight

[Protocol](../../docs/plan/CGROUP_RECEIPT_HARDENING_V1.md).
Local Linux Python 3.12.3 test result: 6 discovered, 3 passed,
3 skipped (actual delegated cgroup kernel prerequisites unavailable).
One of the passing tests ran 15 controlled receipt cases using real
disposable worker and second proof checker, with cgroup receipt and
join wrapper mocked. A valid receipt permitted proof approval; all
14 injected invalid/resource/policy cases blocked approval.
No actual new kernel evidence, no Windows quota evidence, no soak.
[Raw test log](20261129-receipt-preflight.log).
Keep this change off main until the delegated kernel and regression CI
have passed. No claim of exact RSS enforcement or external audit.