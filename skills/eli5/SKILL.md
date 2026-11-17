---
name: eli5
description: Use when asked to explain, describe, or write up a topic for a technically competent audience that lacks project-specific or insider context — onboarding a new teammate, an outside reviewer, external docs, or when the user says "explain to someone unfamiliar", "don't assume inside knowledge", or "assume no context".
---

# Explaining Without Assumed Context

## Overview

You are steeped in this project's jargon, files, and history. Your reader is a sharp engineer who opened the repo five minutes ago.

**Core principle:** Assume full general-technical fluency (git, SQL, HTTP, TypeScript) and ZERO project-specific knowledge. Every project-local name must be introduced before it is used.

**Three tiers of knowledge.** The single hardest calibration mistake is mislabeling a concept's tier. Sort every concept in your material into one of three buckets:

| Tier | What it is | Examples | What to do |
|---|---|---|---|
| **1 — General technical fluency** | Universal engineering knowledge any professional has | git, SQL, HTTP, JSON, REST, typed languages, threads, containers | **Assume known.** Never explain, never quiz. |
| **2 — Specialized domain knowledge** | Transferable but *non-universal* — a strong generalist engineer may or may not know it | OAuth Proof-of-Possession, OBO, app-asserted-user tokens, JWT claims, SAML, Kerberos, mTLS, CRDTs, Raft/consensus, B-tree internals, memory ordering | **Depends on the reader → quiz** (see below). Never silently assume fluency; never silently over-explain. |
| **3 — Project-local names** | This repo's files, tables, components, scripts, internal acronyms | `Directory.Packages.props`, `PlannerAppAssertedUserAccessTokenProviderFactory.cs`, "MTRS", "the shared repo" | **Always define on first use.** The reader cannot possibly know these. Never quiz. |

Tier 2 is the tier the naive skill misses — it is neither "general tech you can assume" nor "project trivia you must define." A talented engineer can be completely fluent in Tier 1 and Tier 3-adjacent reasoning yet have never touched Proof-of-Possession or OBO. Guessing wrong in *either* direction ruins the explanation: assume they know it and they're lost; explain it from scratch and you've buried the point under a lecture they didn't need.

## When to Use

- The user says "explain to someone unfamiliar", "don't assume inside knowledge", "assume no context", or "for a newcomer".
- Writing onboarding docs, a PR description for an outside reviewer, or a design explainer.
- You catch yourself about to name an internal file/table/component as if it were common knowledge.
- Your material leans on **Tier-2 specialized domain knowledge** (auth flows, distributed-systems primitives, cryptography, niche protocols) that a strong engineer might not have — quiz before you assume (see "Calibrate Tier-2").

## The Technique

1. **Start one level up.** Before the specific subject, spend 2–4 sentences on the system it lives in and the problem it solves. A part makes no sense without the whole.
2. **Define every project-local term on first use** — acronyms, file names, scripts, tables, components, internal nouns. Anchor each to a general concept they already know: *"X is a git worktree — a second working directory checked out from the same repo on a different branch."*
3. **Sort concepts into the three tiers, then calibrate.** Never re-explain Tier 1 (git, SQL, HTTP). Always define Tier 3 (project-local names). For Tier 2 (specialized domain knowledge), **don't guess — quiz the reader** (next section) and explain each concept to the depth they asked for.
4. **Explain WHY, not just what.** State what a thing is for and what breaks without it.
5. **Use real names and paths**, not `foo`/`bar` placeholders. Concreteness from the actual project beats abstraction.
6. **Layer it:** context → the thing itself → the decision or implication.
7. **Draw diagrams in Mermaid, never ASCII art.** Markdown viewers render Mermaid and reflow it to any width; ASCII boxes break as soon as lines wrap on a phone or a narrow pane.
8. **Give hard concepts an authoritative next step when the draft meets the Subagent Review Gate threshold.** Follow "Read-More Links for Hard Concepts"; a link extends the explanation and never replaces defining the concept.
9. **Review substantial explanations with a fresh agent.** When a draft contains 3+ load-bearing Tier-2 concepts, a security/architecture decision, or durable documentation, run the Subagent Review Gate before presenting it.

## Calibrate Tier-2 — quiz before you assume

You cannot tell from a stranger's job title whether they know Proof-of-Possession or OBO. Two equally-talented engineers need opposite documents: one wants the jargon taught from scratch, the other wants you to skip straight to the decision. So **ask**, don't guess.

**Step 1 — Detect.** After reading your material, list the Tier-2 concepts that are *load-bearing* — the ones the reader must understand for the explanation to land. Exclude Tier-1 (assume) and Tier-3 (always define). If the list is empty, skip the quiz and write normally.

**Step 2 — Quiz** (whenever the reader can be reached, even asynchronously). A reader who is away and will read the result later is still reachable: send the quiz through whatever asynchronous channel the session has, before drafting, and keep researching while it waits; calibrate the draft when the answer arrives. Use the `ask_user` tool (or that asynchronous equivalent) with **one grouped multi-select form**. List each load-bearing Tier-2 concept and let the reader mark how much they want on it. Offer three depth levels per concept:
   - **Know it** — use the term freely, at most a one-line parenthetical reminder.
   - **Refresher** — 1–2 sentence reminder plus a concrete analogy before using it.

   An analogy only lands if the reader knows what it compares to, so the anchors are quizzed too: in the same form, list the systems you would compare each concept to ("Postgres WAL", "APNs", "SSH keys") and use only the ones the reader marks. Without a confirmed anchor, explain the concept directly from Tier-1 building blocks (processes, files, HTTP, data structures). Never anchor a technical reader to everyday objects (post offices, wax seals, ledgers): it condescends and explains nothing.
   - **From scratch** — full build-up in dependency order (e.g. bearer → PoP → AT_POP → AAU, each concept built on the previous one).

   Keep it to a single form. Cap it at ~6–8 concepts; if there are more, quiz only the most load-bearing and default the rest to Refresher. Example form fields: a multi-select for "explain from scratch", a multi-select for "just a refresher", and treat everything left unchecked as "know it."

**Step 3 — Calibrate.** Write each Tier-2 concept to exactly the depth requested. This is the difference between two documents built from the *same facts*: a "from scratch" version teaches every auth concept (right for a reader weak in identity), while a "migration report" version uses them freely and spends its space on rigor and the decision (right for a reader already fluent). Same facts, different calibration — the quiz is how you pick which one to write.

**Fallback when you cannot ask** (no channel reaches the reader at all: a batch job, a PR description for unknown reviewers, public docs; "the user is away" does not qualify): do **not** silently pick a side. Default every Tier-2 concept to **Refresher** depth — a one-line definition plus analogy on first use — and add a short note up front listing the specialized concepts assumed, e.g. *"Assumes familiarity with OAuth bearer tokens, PoP, OBO, and AAU; each is briefly reintroduced on first use."* That way a fluent reader skims past and a weaker reader has a foothold and knows what to go read.

## Read-More Links for Hard Concepts

Apply this when the draft has 3+ load-bearing Tier-2 concepts, a security/architecture decision, or durable documentation. Identify the Tier-2 concepts that require a conceptual jump or have a useful canonical reference, then link them inline:

> **W3C Trace Context** carries trace identity across service boundaries. ([Read more: W3C Trace Context](https://www.w3.org/TR/trace-context/))

Place links according to the reader's calibration:

| Depth | Link placement |
|---|---|
| **Know it** | Usually no link; add one only when the decision depends on an exact specification detail. |
| **Refresher** | Link at the first substantive explanation. |
| **From scratch** | Link once, at the end of the concept's build-up rather than before its prerequisites. |

Rules:

- Prefer primary sources: standards bodies, official product/language docs, and upstream project documentation. For project-local behavior, cite the repository source or authoritative internal documentation.
- Link the concept being taught, not every proper noun: at most one link per load-bearing concept and one per paragraph. A 700–1,500 word explainer normally needs 3–6 links; a longer durable document may exceed that only when separate sections introduce distinct load-bearing concepts.
- Keep the prose self-contained. The reader must understand the explanation without opening the link.
- Use descriptive link text such as `Read more: metric temporality`; never `click here` or a naked URL.
- Verify destinations with a fetch tool when one is available. A sign-in page, search result, redirect to a generic hub, or HTTP success page that does not support the nearby claim does not count.
- Without a fetch tool, use only stable canonical roots you are certain of (a standards landing page or upstream docs home), or omit the hyperlink and name the source in prose. Never invent or recall a deep path speculatively.
- For project-local behavior, prefer repo-relative `path:line` citations or commit-pinned permalinks. Do not link an internal portal the target reader may not access; if it is essential, state the access requirement inline.
- If no authoritative, accessible source is available, mark the detail unresolved rather than adding a plausible-looking link.
- Skip this for short answers and Tier-1 concepts unless a link is specifically requested.

## Subagent Review Gate

The primary author is too close to the jargon to be the only reviewer of a substantial newcomer explanation. After drafting and before presenting, dispatch one read-only reviewer agent.

Give the reviewer:

- the reader's calibrated knowledge level;
- the complete draft;
- primary sources for project-specific claims;
- the checklist below.

Before reviewing prose, build a **term ledger** for every acronym and load-bearing Tier-2/Tier-3 term:

| Term | Exact expansion/name | Plain-language meaning | How it differs from adjacent terms | Primary source |
|---|---|---|---|---|

An entry fails review when:

- the expansion or project-local name was guessed from memory;
- the source does not support the claimed expansion;
- the "definition" only says where it appears, such as "another inner token type";
- the explanation relies on an analogy that changes the actual structure or behavior;
- the term is used before the reader has learned its prerequisites.

If an exact expansion or behavior cannot be sourced, mark it unresolved. Do not invent it, silently omit the expansion, or substitute a vague functional description.

Ask it to report only concrete gaps:

1. **Undefined language:** Is every acronym, specialized term, project-local name, file, and component defined before first use?
2. **Definition quality:** Does each definition explain what the thing represents or does, why it exists, and how it differs from adjacent concepts—rather than circular or vague phrases such as "another token type" or "different mechanics"?
3. **Dependency order:** Does each concept build on prerequisites the reader already understands?
4. **Tier calibration:** Did the draft avoid assuming Tier-2 knowledge marked "From scratch," while not re-teaching Tier 1?
5. **Context and purpose:** Does it establish the surrounding system and explain why each concept matters?
6. **Decision completeness:** Are security, authorization, audit, operational, and ownership implications covered where relevant—not only the most visible trade-off?
7. **Grounding:** Does every term-ledger expansion and every project-specific behavioral claim have a primary source, with inference and uncertainty labeled?
8. **Newcomer test:** Could a sharp engineer who opened the repo five minutes ago explain the conclusion without insider context?
9. **Scope and direction:** Does the draft distinguish the general concept from this project's current implementation, and inbound validation from outbound acquisition or presentation?
10. **Further reading:** Are links calibrated to the reader's requested depth, sparse, accessible, verified when tools permit, and placed at the first substantive explanation (or end of a from-scratch build-up) without replacing definitions?

Fix every valid gap before presenting. If the reviewer reports a factual conflict, verify the primary source rather than choosing the more confident wording.

Short answers with fewer than 3 load-bearing Tier-2 concepts and no durable or high-stakes decision may use the normal pre-send checklist without a subagent.

## Quick Reference — pre-send checklist

- [ ] Would this land for someone who opened the repo 5 minutes ago?
- [ ] Did I sort concepts into the three tiers (general / specialized-domain / project-local)?
- [ ] Did I quiz the reader on load-bearing Tier-2 concepts instead of guessing — or, if non-interactive, default them to Refresher and flag the assumptions?
- [ ] Is every acronym / file / tool / internal name defined on first use?
- [ ] Did I establish the surrounding system before the specific detail?
- [ ] Did I explain *why*, not only *what*?
- [ ] Did I avoid re-explaining general tech they already know?
- [ ] When the review-gate threshold applies, are hard Tier-2 concepts given sparse, accessible `Read more` links calibrated to the requested depth?
- [ ] Real examples, not placeholders?
- [ ] If this is substantial or high-stakes, did a fresh reviewer agent check the full draft and did I resolve every valid gap?

## Common Mistakes

| Mistake | Fix |
|---|---|
| Diving into the specific subject with no surrounding context | Open with the system + the problem it solves |
| Dropping an internal name (script, table, component) as if universal | Define it on first mention, tied to a known concept |
| Over-explaining general tech (condescending) | Assume fluency in git/SQL/HTTP/etc. |
| **Treating specialized domain jargon (PoP, OBO, AAU, Raft, SAML) as if it were general tech** | It's Tier 2 — quiz the reader on it; don't assume they know it |
| **Teaching every domain concept from scratch to a reader who's already fluent** | Quiz first; for "know it" concepts, use the term freely and spend the space on rigor and the decision |
| Trusting the author's own acronym scan for a long, jargon-heavy explanation | Use the Subagent Review Gate; authors rarely notice their own assumed context |
| Expanding an acronym without explaining the concept | Define what it does, why it exists, and how it differs from adjacent concepts |
| Guessing an acronym or internal product name from memory | Require a primary source in the term ledger; unresolved is better than confidently wrong |
| Calling something "another token/type/component" | That describes placement, not meaning; explain its identity semantics and purpose |
| Using an analogy that subtly changes the protocol structure | State the literal structure first, then use the analogy and name its limit |
| Saying two concepts are inherently coupled because this codebase currently combines them | State the general relationship first, then the narrower project-specific implementation |
| Mixing inbound token validation with outbound token acquisition | Name the direction at every boundary: who issues, who sends, and who validates |
| Describing a decision using only its most visible trade-off | Have the reviewer check security, authorization, audit, operations, and ownership implications |
| Leaving a hard concept with no path to authoritative depth — or link-saturating the prose | Apply the calibrated 3–6-link norm; keep prose self-contained and link each load-bearing concept at most once |
| Linking blogs, search results, guessed deep paths, or inaccessible internal portals | Prefer verified standards/official/upstream docs and accessible repo citations; otherwise name the source without linking or mark it unresolved |
| Saying *what* without *why* | Add the purpose and the failure it prevents |
| Abstract `foo`/`bar` placeholders | Use the project's real names and paths |
