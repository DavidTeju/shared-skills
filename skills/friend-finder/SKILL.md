---
name: friend-finder
description: Generate a tiered invite list for any social event by scanning message history, group chats, and contacts. Use when planning parties, trips, game nights, climbing outings, concerts, or any gathering where Femi wants to know who to invite.
user-invocable: true
allowed-tools: Read, Bash, Write, Agent, Grep, Glob, WebSearch
---

# friend-finder

Build a smart, tiered invite list for any event. Not a contact dump — a list of people who'd actually be *down* for this specific thing, with context on why each person is a fit. The list should include people Femi might not think of himself.

## Inputs

Ask Femi (skip questions you can infer from context):

1. **What's the event?** — could be generic ("game night") or specific ("Beyond Wonderland at the Gorge")
2. **Where?** — near where Femi lives now (read USER.md; don't assume), a destination, or doesn't matter. His friends are spread across the cities he has lived in, so the location decides who can easily come and who would have to travel.
3. **How many people?** — intimate (4-6), medium (8-15), open (20+)
4. **Anyone who must be on the list?**

## Before You Start

1. **Read `excludes.txt`** in this skill's directory. One name per line. These people NEVER appear in output. Don't mention them or explain why. Path: `~/.claude/skills/friend-finder/excludes.txt` (symlink) or `~/projects/shared-skills/skills/friend-finder/excludes.txt`.
2. **Check Beeper Desktop is running.** If it's not, stop and tell Femi to start it. Do not proceed without it.

## Step 1: Think

**This is the most important step.** Dispatch a **profiler subagent** to reason deeply about the event. The main agent cannot skip this — you need the profiler's output before you can search for anything.

The profiler's job is to answer these questions:

1. **What is this event *really*?** Not the label — the experience. What does the day/night actually look like for someone attending? If it's a named event, look it up (web search) to get real details: lineup, venue, dates, cost, format.

2. **What kind of person would say "hell yes" to this?** What about them — personality, interests, lifestyle, energy level — makes them a fit?

3. **What's the culture around this?** Every activity has a world beyond the activity itself. What do people *in this world* talk about, reference, joke about in private? Don't self-censor — if the scene involves things people discuss in DMs but wouldn't post publicly, those are valid and often the strongest signals.

4. **What *adjacent* interests predict someone would enjoy this even if they've never done it?** Someone who's never been to a rave but loves dancing and goes to concerts is a real candidate. Someone who's never climbed but backpacks every weekend might love a climbing trip.

5. **What signals would you search for in someone's messages?** Be specific. Produce a keyword list organized into categories. The depth should match the event — a culture-heavy event like a music festival needs 30-50+ keywords across scene terms, artist names, slang, adjacent interests, and private-message signals. A simple hangout like movie night might only need 10-15 social-proximity terms. But if an event *has* a deep culture and you only produced 8 generic keywords, you haven't thought deeply enough.

6. **What actually matters for finding the right people for *this specific event*?** Is this an activity-match problem (festival, climbing trip — the activity matters more than closeness) or a relationship-closeness problem (movie night, dinner — closeness matters more than shared interests)? Or both, weighted differently? Experience with the activity ranks people higher but is not a requirement unless the user says it is. A trait filter may require only what the event truly needs, such as being local, free that date or able to afford it. How should this shape the search strategy? What data is worth gathering and what can be skipped?

**The profiler returns:** the keyword list, group chat relevance assessment, trait filters, and a recommended search strategy. The main agent uses this to drive everything that follows.

## Step 2: Gather

**Always use `scripts/beeper` (the wrapper), never `beeper-desktop-cli` directly.** This applies to the main agent AND all subagents. The wrapper enriches iMessage phone numbers with contact names — without it, subagents get raw phone numbers instead of names. When briefing subagents, include this instruction and use the full path in commands.

Based on the profiler's recommended strategy, gather candidate data. The exact approach depends on the event, but you have these data sources:

### DM conversations (strongest friendship signal)
```bash
scripts/beeper chats search --type single --last-activity-after "<90-days-ago>" --format jsonl --max-items 100
scripts/beeper chats search --type single --last-activity-before "<90-days-ago>" --format jsonl --max-items 100
```

### Small group chats (activity/affinity signal)
```bash
scripts/beeper chats search --type group --format jsonl --max-items 100
```
Filter to groups with < 15 members. Use the profiler's assessment to judge which groups are relevant — think about cultural overlap, not just activity overlap.

### USER.md (curated baseline)
Read `USER.md` in the PA project root (`~/projects/personal_assistant_claude/USER.md`), specifically the **Social Circles** section. These are known friends.

### Keyword message search (activity-specific signals)
```bash
scripts/beeper messages search --query "<keyword>" --chat-type single --format jsonl --max-items 50
```
Use the profiler's keyword list. Run searches in parallel via subagents for speed and to keep results out of main context.

### Enrichment reads (for top candidates)
For the most promising candidates — especially borderline calls or people surfaced by keyword search who aren't in USER.md — read actual recent messages in their DM chats. You're looking for:
- How close is this friendship really? Deep connection or just logistics? Judge it from the whole history: one declined call or a quiet month is not a cooling friendship.
- Any signals about willingness for this specific kind of event?
- Context for a better one-liner in the output

Use subagents for this — one per candidate batch, reading and summarizing.

**Orchestration:** Run independent data gathering in parallel. The profiler's strategy should tell you what's worth doing. For a rave: keyword search is critical, spend tokens there. For movie night: skip keywords, spend tokens reading recent DMs to understand who the chill-hangout friends are.

## Hard Rules

These are non-negotiable regardless of event type:

- **Qualification gate:** A person must have DM history with Femi (any recency) OR be saved in his Contacts (`scripts/lookup-contacts --reverse NAME`) to appear on the list. Group-chat-only people who aren't saved contacts do not qualify. Being in a 60-person climbing group doesn't make you a friend — it makes you a member. Group membership is an *affinity signal* on qualified candidates, not a qualification itself.
- **Exclusion list:** Applied silently. No exceptions.
- **Deduplication:** Same person across iMessage and Instagram = one entry. The beeper wrapper handles phone-to-name mapping.
- **Beeper required:** No fallback. Fail fast.

## Output

In the personal-assistant repository, save `invite-list-<date>.md` inside the
event's existing project folder. Outdoor trips belong under `workspace/outdoors/trips/`,
other trips under `workspace/travel/`, and standalone gatherings under
`workspace/social/`. Follow `workspace/README.md`; do not create a loose root report.

Use:

```markdown
# Invite List: <Event Description>
**Event:** <type> | **Location:** <location> | **Vibe:** <size>
**Generated:** <date>

## Must-Invites
- **Name** — <context>

## Inner Circle
- **Name** — <one-liner: why they're a fit, based on real signals>

## Solid Picks
- **Name** — <one-liner>

## Worth a Shot
- **Name** — <one-liner>

---
*<total> people across <N> tiers. Excludes applied.*
```

**Tiers are by closeness, not activity fit.** Inner Circle is people Femi is close to now; Solid Picks are real friends he sees less; Worth a Shot is looser ties and people he'd like to know better. Activity experience orders people within a tier.

**Scale the output to the event.** A 6-person movie night doesn't need 25 candidates. An open-invite party might. Use judgment.

Each person gets a one-liner explaining **why** — not just who they are, but what signal made them a fit. Informed by actual message context where available:
- "Yosif — you two talked about the Gorge lineup last month"
- "Nathan — Joshua Tree crew, always down for multi-day trips"
- "Aru — always the one pushing the group to try something new"

## Performance

- Use `--max-items` on all beeper calls.
- Parallelize independent searches with subagents.
- Subagents also keep large search results out of main context — each one filters and deduplicates before reporting back.
- Beeper API has rate limits. Space out calls if doing a very wide scan.
