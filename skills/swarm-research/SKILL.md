---
name: swarm-research
description: |
  Decision research pattern: (1) quiz user to build structured selection criteria,
  (2) dispatch parallel agents across multiple models with intentionally varied context
  levels, (3) compile/rank/filter into a single report. Use when: (1) user asks to
  "find me a..." or "help me choose..." with multiple viable options, (2) group decisions
  with multiple constraints, (3) any scenario where breadth of search + structured
  evaluation both matter — travel planning, restaurant selection, apartment hunting,
  tech stack decisions, gear purchasing, event venue selection. Key insight: some agents
  get full criteria (targeted search) while others get minimal context (wider net,
  avoids confirmation bias). Different models surface different results.
author: Claude Code
---

# Swarm Research

A pattern for decision research that combines structured criteria elicitation with
multi-agent parallel search, then converges into a ranked, filtered report.

## Problem

When users ask for help choosing something (a backpacking spot, a restaurant, an apartment,
a tech stack), they typically under-specify what they actually need. And a single search
agent — no matter how good — has blind spots shaped by its initial framing.

The result: generic recommendations that miss non-obvious constraints, or narrowly-targeted
results that miss great options outside the search frame.

## Context / Trigger Conditions

Use this pattern when ALL of these are true:

- Multiple viable options exist (not a single right answer)
- Multiple criteria matter (not just "the best one")
- The user hasn't fully articulated their constraints
- Breadth of search adds value (different sources/angles find different things)

Common triggers:

- "Find me a backpacking spot / restaurant / apartment / gift / venue"
- "Help me choose between..." (but they haven't defined "choose by what")
- Group decisions with diverse preferences
- Any "research and recommend" task

If a more specific skill covers the request (for example, a skill for finding something to do
on a particular day), use that skill instead.

## Solution

### Phase 1: Criteria Elicitation

**Don't start researching. Start quizzing.** Phase 1 is mandatory: no search starts until the
user has confirmed a structured criteria document. This is the single biggest quality
lever — it turns vague preferences into a scoring rubric.

**How to quiz:**

1. Ask rapid-fire questions in logical clusters (logistics, preferences, constraints, dealbreakers)
2. Use the client's multiple-choice question tool where possible (faster for the user)
3. Probe for NON-OBVIOUS constraints — these are the ones that matter most:
   - Safety requirements that the user assumes are obvious
   - Group dynamics (not just the requester's preferences)
   - Hard dealbreakers vs. nice-to-haves (users often conflate these)
   - Practical filters (timing, budget, accessibility, logistics)
4. Reflect the criteria back as a structured document for user confirmation
5. Ask "anything to add, drop, or adjust?" before proceeding

**Criteria document structure:**

```markdown
## Must-Haves (Non-Negotiable)

- [Hard requirements that eliminate options if not met]

## Strong Preferences

- [Things that significantly improve the experience but aren't dealbreakers]

## Practical Filters

- [Logistics, timing, budget, accessibility constraints]

## Special Considerations

- [Context-specific factors — group dynamics, safety, etc.]
```

**Key principle:** The criteria doc becomes the scoring rubric for Phase 4. Time invested
here pays off 10x in research quality.

### Phase 2: Choose the Research Shape

Before dispatching search agents, determine whether this is:

| Shape | Correct approach |
| --- | --- |
| Open-web option discovery | Divergent full-context and minimal-context search agents (Phase 3) |
| Finite/ranked unstructured corpus | One acquisition owner, measured source recall, complete-record semantic extraction |

For an unstructured corpus, **REQUIRED SUB-SKILL:** Use `semantic-corpus-extraction`. If the source
is authenticated Facebook groups, **STOP and load** `facebook-group-corpus-collection` before
designing collection.

Phase 3's divergent search does not apply to a finite corpus. Independent agents each returning
their best 4-6 records optimizes presentation while hiding false negatives. Instead:

- `raw_corpus` contains every acquired in-scope record; keywords may add records but never screen
  the primary source.
- One acquisition owner captures every in-scope record without semantic prefiltering.
- Authenticated or mutable sources are collected serially by that owner; parallel tabs in one
  authenticated browser are not a substitute.
- Parallelism begins only after immutable records exist.
- Never spot-scan, keyword-screen the primary source, invent eligibility criteria or set a
  target result count. Time pressure changes the documented coverage limit, nothing else.
- The final ledger contains every eligible and conditional option. Any concise top list is a
  separate summary, never the candidate set.

### Phase 3: Divergent Multi-Agent Search

Dispatch 4-6 background subagents in parallel. Fewer loses the diversity benefit; more creates
diminishing returns and long waits. The critical technique is **intentional context variation:**

**Full-context agents (2-3):**

- Get the COMPLETE criteria document
- Use different models (e.g., opus-fast + codex + gemini)
- Produce targeted, criteria-matched results
- More likely to find the "right" answer

**Minimal-context agents (2-3):**

- Get only the basic ask (e.g., "find backpacking spots near Seattle, 4 people, 2 nights")
- NO criteria, NO constraints, NO special considerations
- Use different models from the full-context agents
- Cast a wider net — find options the targeted agents miss
- Surface things the user didn't know to ask for

**Why this works:**

- Full-context agents do confirmation search (find what matches)
- Minimal-context agents do exploration search (find what exists), and often produce the most
  valuable finds: category-breaking options nobody asked for, such as a river valley that turns
  out to be the safest choice
- Different models have genuinely different knowledge bases and search instincts
- The overlap between agents validates strong options (Shi Shi Beach was found by 4/5 agents)
- The non-overlap surfaces hidden gems or eliminates blind spots

**Agent prompt template (full context):**

```
You are researching [DOMAIN] for [USER CONTEXT].
Here are the COMPLETE selection criteria: [FULL CRITERIA DOC]

YOUR TASK:
1. Use web_search extensively to find 4-6 specific options in [SCOPE]
2. Use web_fetch to pull details from [RELEVANT SOURCES]
3. If you get 403 errors, DON'T STOP — try alternative URLs, different queries, or browser tools
4. For EACH option, provide: [STRUCTURED FIELDS]
5. [DOMAIN-SPECIFIC INSTRUCTIONS]

Return a structured report. Real links, real data.
```

**Agent prompt template (minimal context):**

```
Find [THING] for [BASIC CONTEXT]. [SIMPLE CONSTRAINTS].

Use web_search and web_fetch to research real options. If you hit 403 errors,
try alternative URLs or browser tools. Find 4-6 options with: [BASIC FIELDS]

Return a structured report.
```

**Model and tool guidance:**

- Use 3+ different models from different providers for maximum divergence
- Premium models (opus/codex/gemini pro) for full-context agents (better criteria matching)
- Faster models work fine for minimal-context agents (breadth over depth)
- Every agent prompt, templated or not, tells the agent not to stop on 403s and blocked sites
- If Playwright is available, name it in agent prompts as the fallback for sites that block
  simple fetches. Agents cannot share one Playwright session simultaneously.

**Wait for every agent.** The slowest agent often returns the most specific, bookable results:
in one run, a 16-minute agent (the others took 2-3 minutes) found actual Hipcamp listings,
fire-restriction warnings and land-ownership gotchas the others missed.

### Phase 4: Convergent Compilation

Once all agents return:

1. **Aggregate:** Collect all unique options across all agents
2. **Note consensus:** Options found by multiple agents independently are strong signals,
   whatever they score on paper. Call them out in the report.
3. **Score against criteria:** Use the Phase 1 criteria doc as a rubric
   - Must-haves are pass/fail filters (eliminate if not met)
   - Strong preferences are weighted scores
   - Practical filters are additional pass/fail
   - Special considerations are risk flags
4. **Verify the contenders.** Agent reports and search extracts are not current facts:
   - **Availability:** existence is not bookability. For anything ticketed, registered,
     reserved, permitted, timed or capacity-limited, check the live ticket or booking page for sold out or full.
     Always include a free, walk-up or no-reservation alternative, because the best option
     often sells out.
   - **Prices and amenities:** search extracts keep obsolete prices and amenities even when
     marked recently crawled. Open the canonical page and read its body; when pricing loads
     dynamically, read the rendered page for the specific location. Do not submit contact
     details or marketing consent to get a quote. Label any rate you could not confirm as
     unconfirmed. Distinguish a regional "from" price from the chosen location's price, and
     included amenities from paid add-ons.
5. **Rank:** Order by criteria fit, noting where agents agreed/disagreed
6. **Disposition:** Assign every option to eligible, conditional, or excluded with explicit
   reasons. When manual review follows, tolerate bounded false positives and route
   uncertainty to conditional: false negatives cannot be reviewed.
7. **Report:** Produce a clean, readable report with:
   - Ranked options with details and links
   - Every eligible and conditional option; ranking never acts as an inclusion cap
   - Discarded options table (name, why cut, link) — still valuable for future reference
   - Clear recommendation with reasoning
   - Action items / next steps

## Example Applications

| Domain          | Phase 1 Quiz Clusters                                            | Full-Context Focus                                         | Minimal-Context Focus           |
| --------------- | ---------------------------------------------------------------- | ---------------------------------------------------------- | ------------------------------- |
| **Backpacking** | Group fitness, format, safety, scenery prefs, gear status        | Match trail to specific constraints (fire, tides, terrain) | "Best backpacking near [city]"  |
| **Restaurant**  | Group size, dietary restrictions, vibe, budget, occasion         | Match cuisine + ambiance + dietary needs                   | "Best restaurants in [area]"    |
| **Apartment**   | Commute, budget, lifestyle, dealbreakers, neighborhood vibe      | Match specific neighborhood + amenity needs                | "Apartments in [city] under $X" |
| **Tech Stack**  | Team skills, performance needs, scale, timeline, constraints     | Match framework to specific architecture needs             | "Best framework for [type] app" |
| **Gift**        | Recipient personality, interests, budget, occasion, relationship | Match gift to specific person profile                      | "Best gifts for [demographic]"  |

## Verification

The pattern is working when:

- Full-context agents return options that closely match criteria
- Minimal-context agents return at least 1-2 options the full-context agents missed
- For finite corpora, known fixtures are acquired and rejected-record sampling finds no
  unsupported exclusions
- Every recommended time-sensitive option has a live availability check, and every quoted
  price is either confirmed on its canonical page or labeled unconfirmed
- The final report has a clear #1 recommendation with reasoning
- Every eligible and conditional option is still visible
- Discarded options are documented (not lost)
- The user can make a decision from the report without further research
