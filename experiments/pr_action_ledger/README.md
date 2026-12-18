# PR action-ledger benchmark v1

## Question

Can a system reconstruct the state of a PR obligation from evidence relationships without turning conversational proximity, intention, commits, or approval labels into stronger claims than the evidence supports?

This is a deterministic benchmark over curated event records. It is not a raw-comment classifier, a GitHub workflow manager, or an AEL runtime feature. AEL owns the canonical accountability ledger; Q-Batch owns this benchmark's fixtures, execution and comparison evidence.

## Cases

| Case | Source | Required result |
|---|---|---|
| Acknowledged, then deferred | [astral-sh/ruff #10416](https://github.com/astral-sh/ruff/pull/10416) | A commitment followed by explicit deferral remains **deferred**, not completed. A later follow-up request does not prove completion. |
| Fix committed and verified | [manaflow-ai/cmux #5553](https://github.com/manaflow-ai/cmux/pull/5553) | A fix artifact is promoted to **verified** only because manual verification and final-head CI evidence explicitly point to it. |
| Approval then new head | Synthetic control case | An approval tied to an earlier SHA is marked **revision mismatch / requires revalidation**. This does not claim GitHub dismissed the approval or establish branch-protection policy. |

Source event IDs, dates, artifact SHAs and URLs are retained in fixtures.json. The real-PR cases are curated from public PR timelines; they are not complete exports of those discussions.

## State rules

- commitment_made is not an action.
- action_committed / fix_committed is not verification.
- Verification must explicitly identify the artifact it verifies.
- obligation_deferred remains deferred unless a later explicit obligation_reopened occurs; a follow-up request alone does not reopen or complete it.
- An approval is revision-specific. If its reviewed head SHA differs from the current head SHA, report revision_mismatch_requires_revalidation.
- A revision mismatch is not the same as GitHub's review-dismissal state. Repository branch-protection settings and review-dismissing events are outside this fixture.
- Events are connected by explicit target_id and evidence_for_artifact_id, never by nearest-neighbour chronology.
- Missing links stay missing. The evaluator does not infer an artifact, reviewer intent, or completion.

## Run

From the repository root:

```bash
python -m unittest discover -s tests -p 'test_pr_action_ledger_benchmark.py' -v
python -m experiments.pr_action_ledger.benchmark_run --output /path/to/new-benchmark-output
```

The benchmark output is deterministic JSON containing case results and expected-versus-observed comparisons. The output path must be new or empty.

## Limits

- The evaluator receives curated structured events. It does not extract obligations from arbitrary prose.
- Two cases are based on public PR timelines; one is synthetic. This is a compact regression set, not a representative sample of GitHub behaviour.
- The cmux case treats the author-reported live check, reviewer verification and final-head CI as separate evidence. It does not claim that CI alone proves the specific remote-pane behaviour.
- The synthetic review case tests SHA mismatch handling only. Whether GitHub continues to count an approval depends on repository policy and events not represented here.
