---
name: friend-finder
description: Generate a tiered invite list for any social event by scanning message history, group chats, and contacts. Use when planning parties, trips, game nights, climbing outings, concerts, or any gathering where Femi wants to know who to invite.
user-invocable: true
allowed-tools: Read, Bash, Write, Agent, Grep, Glob, WebSearch
---

# friend-finder

Build a smart, tiered invite list for any event by cross-referencing message history, group memberships, and contacts.

## When to Use

- "Who should I invite to X?"
- "Help me build a guest list for..."
- "Who would be down for climbing/hiking/game night/road trip?"
- Any event planning that needs a people list

## Inputs

Ask Femi (skip questions you can infer from context):

1. **Event type** — climbing, hiking, game night, concert, road trip, party, skiing, etc.
2. **Location** — Seattle (local), destination (travel), or remote-friendly
3. **Vibe/size** — intimate (4-6), medium (8-15), open (20+)
4. **Any must-invites?** — people to include regardless of scoring

## Exclusion List

**Before generating any list**, read `excludes.txt` in this skill's directory (alongside this SKILL.md). One name per line. These people NEVER appear in output, no matter what the data says. Don't mention them or explain why they're excluded.

The file path is: `~/.claude/skills/friend-finder/excludes.txt` (symlink) or the source at `~/projects/shared-skills/skills/friend-finder/excludes.txt`.

## Workflow

### Phase 1: Build the Activity Profile

**The quality of your keyword list determines the quality of every candidate you find.** Spend real time here before touching any data.

**If the event is a specific named event** (a festival, concert, show, race, etc.) rather than a generic activity, look it up first — web search if needed. Identify: what kind of event it is, genre/vibe, location, dates, cost, what the crowd is like. Then build the profile from that understanding.

Ask yourself:

**"What kind of person would be down for this?"**

Break the activity down along these dimensions:

- **Physical demand** — Is this strenuous (backpacking), moderate (climbing), or chill (game night)?
- **Outdoors vs indoors** — Outdoor adventure people? Homebody social types?
- **Travel required** — Local (Seattle), day trip (1-2 hrs), destination (flight/road trip)?
- **Cost/commitment** — Free hangout? Gear rental? Multi-day trip with planning?
- **Skill/experience** — Does this need prior experience or is it beginner-friendly?
- **Social vibe** — Intimate crew who know each other? Open invite where strangers mix fine?
- **Culture/scene** — Every activity has a culture beyond the activity itself. A rave isn't just music — it's a scene. A climbing trip isn't just climbing — it's a lifestyle. Think about what someone who's *into this* talks about, does on weekends, posts about. Search for signals of cultural affinity, not just the activity name. Don't self-censor — if a scene involves things people discuss in private messages, those are valid search signals.

From this, derive:

1. **Search keywords** — Two layers:
   - **Scene keywords:** Words someone *immersed in this scene* would use — event-specific terms, genre terms, culture/slang, adjacent scenes, and things people discuss in DMs but not publicly.
   - **Affinity keywords:** Broader terms that signal someone would *enjoy* this even if they've never done it. Think about adjacent interests, personality traits, and lifestyle signals. Someone who's never been to a rave but loves dancing, goes to concerts, and is adventurous is a real candidate.

   Aim for 30+ keywords across both layers, organized into categories. A list of 8 generic keywords means you haven't thought deeply enough.
2. **Relevant group chats** — Which of Femi's group chats signal affinity? A climbing chat signals outdoor/adventure affinity, not just climbing. A trip-planning chat signals travel-willingness.
3. **Trait filters** — What matters for this event? Locality? Physical fitness? Schedule flexibility? Travel willingness?

This profile drives everything that follows. No hardcoded activity categories — the agent reasons fresh each time.

**Gate: Do not move to Phase 2 until you have written out the full keyword list (30+ terms) and group chat relevance assessment. Show your work — this is the foundation for every search that follows.**

### Phase 2: Gather Candidates

Use the `beeper` wrapper (always `scripts/beeper`, never `beeper-desktop-cli` directly).

**Step 2a: DM conversations (strongest signal)**

```bash
# Recent DMs — active friendships
beeper chats search --type single --last-activity-after "<90-days-ago>" --format jsonl --max-items 100

# Older DMs — dormant but real friendships
beeper chats search --type single --last-activity-before "<90-days-ago>" --format jsonl --max-items 100
```

From each DM, extract: participant name, last activity timestamp, platform.

**Step 2b: Small group chats (activity signal)**

```bash
beeper chats search --type group --format jsonl --max-items 100
```

Filter to groups with **< 15 members**. For each group:
- Extract group name — use the activity profile from Phase 1 to judge relevance. Don't just match the exact event type. A hiking group is relevant for a snowboarding invite because it signals outdoor/adventure affinity.
- Extract member names and tag them with the inferred affinity.

**Important:** Group membership alone does NOT qualify someone. They must ALSO appear in Step 2a (DMs) or Phase 2c (USER.md). A person in a 12-person group chat who has never DM'd Femi is not a friend — they're an acquaintance.

**Step 2c: USER.md baseline**

Read `USER.md` in the PA project root (`~/projects/personal_assistant_claude/USER.md`), specifically the **Social Circles** section. Extract:
- Close friends (names, how Femi knows them)
- Group memberships (and what activity each group implies)
- Work colleagues mentioned

These are known friends — they qualify as candidates even without DM history in beeper.

**Step 2d: Activity-signal search**

Using the search keywords from Phase 1, scan DMs for activity-relevant conversations:

```bash
# Run these in parallel via subagents for speed
beeper messages search --query "<keyword1>" --chat-type single --format jsonl --max-items 50
beeper messages search --query "<keyword2>" --chat-type single --format jsonl --max-items 50
```

This catches people who discuss related activities in DMs but aren't in any relevant group chat. A friend who once said "we should go skiing" is a real signal for a snowboarding invite.

### Phase 3: Score and Tier

Each candidate must pass the **qualification gate** first:
- Has DM history with Femi (any recency), OR
- Is listed in USER.md social circles

No exceptions. Group-chat-only people do not qualify.

Then score qualified candidates:

| Signal | Weight | Notes |
|--------|--------|-------|
| **DM recency** | High | Last message < 30 days = strong, < 90 days = moderate, older = weak but still valid |
| **DM frequency** | High | Multiple recent conversations > one old thread |
| **USER.md listed** | High | Curated by Femi = trusted signal |
| **Activity profile match** | Medium | Matches traits from Phase 1 — in a relevant group chat, discusses related activities, or has demonstrated the right affinity |
| **Locality match** | Medium | For local events: Seattle-area people score higher. For trips: distance matters less, travel-willingness matters more |
| **Group chat only** | Zero | Doesn't qualify — see gate above |

**Tier assignment:**

- **Must-invites** — Anyone Femi specified, regardless of scoring.
- **Inner circle** — Strong relationship AND strong activity profile match. These people would definitely be down.
- **Solid picks** — Strong on one axis (great relationship but unproven interest, or proven interest but less close). Worth inviting.
- **Worth a shot** — Dormant friendship with relevant affinity, or active friend trying something new. The "why not?" tier.

### Phase 4: Output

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
- **Name** — <one-liner: how you know them, why they're a fit>

## Solid Picks
- **Name** — <one-liner>

## Worth a Shot
- **Name** — <one-liner>

---
*<total> people across <N> tiers. Excludes applied.*
```

Each person gets a one-liner explaining WHY they're suggested — not just who they are, but what signal made them a fit. Examples:
- "Yosif — climbs with you every Tuesday, always down for outdoor stuff"
- "Nathan — Joshua Tree crew, has done multi-day trips before"
- "Quinn — haven't talked in a bit but messaged about skiing last winter"

## Performance Notes

- Beeper API has rate limits. Space out calls if doing a wide scan.
- Use `--max-items` on all beeper calls to avoid pulling thousands of results.
- Parallelize independent beeper calls (especially Step 2d keyword searches) with subagents.

## Edge Cases

- **Same person, multiple platforms:** Beeper may show someone in both iMessage and Instagram DMs. Deduplicate by name. The beeper wrapper's contact enrichment handles iMessage phone-to-name mapping.
- **Nicknames vs real names:** Some beeper chats use display names that differ from real names. Cross-reference with USER.md to resolve.
- **Large group chats (15+ members):** Skip for member extraction. Only use as an affinity signal if someone from that group ALSO has DM history.
- **No beeper running:** Stop and tell Femi to start Beeper Desktop. Do not proceed without it.
