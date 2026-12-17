# Prompt change log

Each version changes one group of things, so a difference in the Phase 7 results can be traced to a specific change.

| Version | What changed | Why | What improved |
|---|---|---|---|
| v1 | Bare instruction: answer using the context. | Baseline to measure against. | — |
| v2 | Answer only from sources; cite `[n]` after each sentence; exact refusal sentence. | v1 declined some out-of-scope questions (e.g. "NHVR rule 47B") in its own words, which the evaluation can't detect, answered others from outside knowledge, and gave no `[n]` citations. | Exact refusals: 0 of 2 → 2 of 2, and citations in every answer (notebook 05). v2 was not run on the full test set. |
| v3 | Jurisdiction rule (split US / Australia answers); format limits (direct answer, ≤4 bullets, <150 words, date footer); injection guard. | Mixed-country questions blended FMCSA and NHVR rules; answers varied in length; retrieved text could carry instructions. | Compared with v1 on the full test set: exact refusals 0 of 6 → 6 of 6. Hallucination rate unchanged (12% → 12%): all four v3 cases are the date footer. Correctness 94% → 91%, one question, so within noise. |
