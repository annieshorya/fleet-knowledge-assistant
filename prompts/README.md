# Prompt change log

Each version changes one group of things, so a difference in the Phase 7 results can be traced to a specific change.

| Version | What changed | Why | What improved (fill in from `eval/results.csv`) |
|---|---|---|---|
| v1 | Bare instruction: answer using the context. | Baseline to measure against. | — |
| v2 | Answer only from sources; cite `[n]` after each sentence; exact refusal sentence. | v1 declined out-of-scope questions (e.g. "NHVR rule 47B") in its own words, which the evaluation can't detect by string match, and gave no `[n]` citations. | Correct refusals: _ of 6 → _ of 6 |
| v3 | Jurisdiction rule (split US / Australia answers); format limits (direct answer, ≤4 bullets, <150 words, date footer); injection guard. | Mixed-country questions blended FMCSA and NHVR rules; answers varied in length; retrieved text could carry instructions. | Hallucination rate: _% → _% |
