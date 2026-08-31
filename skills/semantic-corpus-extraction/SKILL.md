---
name: semantic-corpus-extraction
description: Use when filtering or ranking candidates from unstructured text where role, intent, relationships, constraints, or source coverage determine eligibility.
---

# Semantic Corpus Extraction

## Overview

Separate **acquisition recall** from **classification precision**. Build a defensible corpus first,
then semantically map every complete record into typed facts, then filter those facts.

## Required Pipeline Shape

A valid workflow has four exact sets:

```text
raw_corpus       = every acquired in-scope record
semantic_records = exactly one typed record per raw record
dispositions     = exact partition into eligible / conditional / excluded
report           = every eligible + every conditional + every excluded reason
```

Keyword tagging may annotate `raw_corpus`; it never determines membership. A recommended summary
may highlight any number of records, but the report's candidate ledger remains exhaustive.

## Decision Gate

| Method | Use for |
| --- | --- |
| Regex | IDs, URLs, exact structured timestamps, schema validation, normalization after meaning is known |
| Sampling | Learning source vocabulary, designing queries/schema, estimating coverage |
| Full semantic extraction | Who wants what, offer vs request, workplace vs residence, preference vs requirement, compatibility |

If role or eligibility depends on sentence meaning, raw-prose regex filtering is forbidden.

## Workflow

1. **Sample before rules.** Stratify across every source, short/long records, offers, seekers,
   commercial posts, comments, stale records, and unusual wording.
2. **Build a union corpus.** Combine primary feeds/lists, supplemental search, repeated runs,
   comments, and user-provided links. Track known fixtures and marginal new-ID yield.
3. **Expand complete records.** Resolve canonical source, full text, author/candidate identity,
   date, attachments, and relevant comments. Missing source text means `partial` or `unavailable`.
4. **Define the schema before filtering.** Include actor, role, candidate unit, desired residence,
   work location, timing, budget, requirements/preferences, completeness, evidence, and per-field
   confidence.
5. **Extract every record.** For small corpora, use the lead model manually or parallel
   Haiku/Luna batches. Extract facts only—no ranking or eligibility decisions.
6. **Validate semantics.** Dual-extract a deterministic sample. Manually review disagreements,
   low-confidence fields, every hard reject, known fixtures, and a stratified random sample.
7. **Filter typed fields.** Hard-exclude only from high-confidence facts. Unknowns become
   conditional.
8. **Report exhaustively.** Surface every eligible and conditional candidate; list every
   exclusion and reason. A recommended order is separate from inclusion.

## Recall Before Precision

When manual review follows, tolerate bounded false positives. Reviewers can remove extras; they
cannot recover false negatives.

**Output contract:** the candidate ledger contains **every** eligible and conditional record.
Never use a numeric cap—before or after review—to define who appears in the ledger. If the user
wants brevity, add a separate recommended order or summary above the complete ledger.

When describing the workflow, state explicitly:

```text
keyword prefilter on raw corpus: no
numeric cap on candidate ledger: none
unknown semantic fields: conditional
```

## Required Validation

- Every source record has exactly one semantic record.
- Every output record has exactly one disposition.
- Known fixtures are acquired and semantically correct.
- Rejected-record sampling finds no unsupported exclusions.
- Coverage limitations and unverified fields remain explicit.

## Common Mistakes

- Treating ranked search results as the corpus.
- Designing keywords before sampling.
- Semantic extraction only on regex-selected records.
- Letting a lightweight model filter while extracting.
- Treating missing data as false.
- Reviewing positives without auditing false negatives.

## Red Flags — Stop

- "Rules first, semantics only for the ambiguous 20%."
- "Aim for a shortlist of 20/25/30."
- "The manual reviewer can catch whatever matters."
- "This post probably means..."

These mean the extraction/filter boundary is wrong. Extract every complete record first.
