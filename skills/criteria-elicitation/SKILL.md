---
name: criteria-elicitation
description: |
  Build the criteria a recommendation will be judged against, before any searching. Use
  when another skill says to load it, or before research or a recommendation where what
  the user wants is partly unknown. Two modes: full (quiz the user and get the criteria
  confirmed before any search) and light (infer from the context already available and
  ask only about gaps that would change the answer).
user-invocable: false
---

# Criteria Elicitation

## Outcome

A criteria document that the search uses to target options and the ranking uses as its
rubric. The calling skill names the mode. Without one, choose by the cost of a wrong
assumption: full mode when it would waste a long search or the user must live with the
result (a booking, a purchase, a lease); light mode when the result is a same-day pick the
user can overrule cheaply.

## Step 1: Gather what is already known

Before asking anything, collect what the context already answers: the request, the
conversation so far, any profile or preference files the project provides, and every
source the calling skill names (messages, calendars, saved lists). Record each criterion
with its source. Never ask a question the context already answers.

## Step 2: Find the gaps that matter

List the criteria still unknown. Keep a gap only when a different answer would change
which options qualify or how they rank; fill every other gap with a stated default. In
light mode, a gap that only reorders options is defaulted, not asked.

The gaps that matter most are the non-obvious ones:

- Safety requirements the user assumes are obvious
- Group dynamics, not just the requester's preferences
- Hard dealbreakers versus nice-to-haves, which users often conflate
- Practical filters: timing, budget, accessibility, logistics

## Step 3: Ask

| | Full mode | Light mode |
|---|---|---|
| Questions | Rapid-fire, in clusters: logistics, preferences, constraints, dealbreakers | Default to a stated assumption. Ask (at most two) only when no sensible default exists and a wrong guess would make the whole answer useless; never to refine a ranking |
| Format | The client's multiple-choice question tool where available | Same |
| Confirmation | Show the criteria document and ask "anything to add, drop, or adjust?"; no search starts until the user confirms it | State the assumed criteria in a line or two alongside the results; do not wait for confirmation |

## The criteria document

```markdown
## Must-Haves (Non-Negotiable)

- [Hard requirements that eliminate options if not met] (source)

## Strong Preferences

- [Things that significantly improve the result but aren't dealbreakers] (source)

## Practical Filters

- [Logistics, timing, budget, accessibility constraints] (source)

## Special Considerations

- [Context-specific factors: group dynamics, safety, etc.] (source)
```

Mark each line's source: stated, asked, inferred from a named source, or default. In light
mode the document can stay in working notes; in full mode the user sees it.

## Scoring with it

- Must-haves and practical filters are pass/fail. An option that fails one is excluded.
- An option whose pass/fail answer is unknown is conditional, not excluded.
- Strong preferences are weighted scores.
- Special considerations are risk flags shown beside the option.
