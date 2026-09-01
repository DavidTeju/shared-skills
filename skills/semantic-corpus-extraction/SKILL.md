---
name: semantic-corpus-extraction
description: Use when semantically mapping or filtering large unstructured corpora, especially when role, intent, relationships, source recall, batch collapse, shortcut scripts, or parallel extraction quality can change eligibility.
---

# Semantic Corpus Extraction

## Core Principle

Separate **acquisition recall**, **semantic interpretation**, and **typed filtering**.

**A keyword/regex program is never a substitute for semantic reading.** Violating this rule for
"obvious," "high-confidence," repetitive, or deadline-constrained records violates the method.
Regex may parse structural syntax only after meaning is known.

## Required Sets

```text
raw_corpus       = every acquired in-scope record
semantic_records = exactly one typed record per raw record
dispositions     = exact partition: eligible / conditional / excluded
report           = every candidate plus every exclusion reason
```

Unknowns become conditional. No numeric cap defines the candidate ledger.

## Pipeline

1. **Sample before query design.** Cover every source, short/long records, offers, seekers,
   commercial posts, comments, stale records, and unusual wording.
2. **Build a union corpus.** Combine primary feeds/lists, repeated supplemental search, comments,
   direct links, fixtures, and a final delta. Measure marginal ID yield.
3. **Expand complete records.** Resolve canonical source, complete text, identity, date,
   attachments, and source completeness.
4. **Define typed facts before filtering.** Include actor, role, candidate unit, residence versus
   workplace, timing, budget, requirements versus preferences, evidence, and confidence.
5. **Extract every record semantically.** The model reads each complete record. It does not call a
   keyword classifier, generate a regex ladder, prefill "easy" records with rules, or omit
   irrelevant/spam records.
6. **Compile deterministically.** Code owns structural fields, enum/type validation, exact record
   count, stable IDs, and deterministic fields such as timestamp-derived currentness. A compiler
   may align evidence to exact source spans; it must not launder unsupported semantic claims.
7. **Validate structure, provenance, and content.** See the required gates below.
8. **Filter typed fields only.** Hard-exclude only from supported high-confidence facts.
9. **Report exhaustively.** Recommended order is separate from inclusion.

## Batch Execution Contract

For truly large batch sets, use a resumable bounded-parallel runner, preferably programmatic
`copilot -p`, rather than manually dispatching dozens of prompts. For a small handful of
concurrent jobs, use normal task subagents; `copilot -p` is not a four-agent replacement.

Each invocation owns one input and one output:

1. Move any pre-existing output to a unique backup **before** invoking the model.
2. Require the current invocation to create a fresh output.
3. Accept only exact input count/order/IDs plus schema validation.
4. Preserve raw pre-compile model output for provenance review.
5. Retry failed or suspect batches with an alternate model; never accept stale output.

```python
with ThreadPoolExecutor(max_workers=4) as pool:
    results = list(pool.map(run_copilot_prompt, jobs))
assert all(result.fresh_output_valid for result in results)
```

## Required Validation Gates

### Structural

- Exactly one semantic record per source record; no omissions or duplicates.
- Schema, enums, confidence keys, structural fields, and deterministic fields pass.
- Evidence is an exact source/media span or an explicit metadata-status marker.

### Provenance

- No extraction scripts, keyword ladders, generated constants, or scratch reports in deliverables.
- Scan raw backups for repeated fingerprints such as identical evidence prefixes, constant
  confidence profiles, or byte-identical script output.
- A fresh run that fails cannot succeed because an older output file exists.

### Content quality

- Compare per-batch populated-field density against the corpus median. A rich-text batch far below
  the normal density is suspect even when `post_role` is populated.
- Flag constant/all-unclear roles, empty candidate/location/timing/budget fields, and abnormal
  role distributions.
- Run role-inversion probes for phrases such as "looking for," "needed," "available," and
  "takeover"; probes nominate manual review and never classify automatically.
- Verify known fixtures and a stratified random sample.
- Dual-extract a deterministic sample; adjudicate critical-field disagreements.
- Conservative support checks clear budgets, neighborhoods, or names absent from source evidence.

Quarantine suspect batches and rerun them. Do not send structurally valid null collapses into
filtering.

## Evidence Is Not Semantics

An evidence string being a literal substring proves only exactness. It does not prove the quote
supports the extracted value. Full-post fallback evidence, budgets without a matching amount, and
neighborhoods absent from the source require correction or uncertainty.

## Rationalizations

| Excuse | Reality |
| --- | --- |
| "Regex handles the obvious 70%." | Offer/request, work/residence, and preference/requirement fail precisely in obvious-looking text. |
| "A senior approved the faster script." | Authority and deadlines do not convert lexical rules into semantic interpretation. |
| "The schema passes." | Null collapses and confidently wrong roles are schema-valid. |
| "The model can review a sample afterward." | Sampling cannot recover records misclassified before review. |
| "The existing output has the right count." | A failed invocation did not produce it; move stale output aside first. |
| "Exact evidence means the value is supported." | A literal but irrelevant quote can still launder a hallucinated field. |

## Red Flags - Stop

- Generating `extract_batch.py` or a keyword decision ladder.
- "High-confidence obvious records can use rules."
- Every rich-text record becomes `unclear`, `not_applicable`, or constant defaults.
- One batch has dramatically lower field density than its peers.
- A failed run is accepted because the output path already exists.
- Validation checks shape but not provenance or semantic distribution.

Any red flag means: quarantine the batch, inspect raw provenance, and rerun semantically with an
alternate model before filtering.
