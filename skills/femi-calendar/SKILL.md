---
name: femi-calendar
description: |
  Manage Femi's Google Calendar schedule. Use when:
  (1) adjusting today's schedule (running late, skipping something, pushing blocks),
  (2) adding, moving or skipping events, (3) finding a free slot or checking conflicts,
  (4) checking what's on the calendar.
  Contains gog command patterns, which calendars to query, how to handle work
  conflicts, color codes, and his scheduling rules.
author: Ori
---

# Femi's Calendar Management

## Quick Reference

**Calendar ID:** `primary` (his personal Google calendar)
**Tool:** `gog` CLI (`/opt/homebrew/bin/gog`). Load the `gog` skill first.
**Timezone:** America/Los_Angeles (PST/PDT)
**Where he lives, works and trains:** `USER.md` in the personal-assistant repo. This skill
holds calendar mechanics and scheduling rules only; read those facts there.

## What the Calendar Holds

- **No recurring weekly structure.** Work hours, commute, gym and climbing are not recurring
  events. The recurring entries are household reminders, a monthly group ride and birthdays.
- **The trash, recycling and compost bin reminders are a chore shared with his roommates.**
  He does not have to be home for them. Never treat one as a constraint or mention it when
  describing when he is free.
- **Days are planned ad hoc.** Some days are a run of 15-30 minute blocks; most hold only
  appointments and plans. Read the last two weeks before proposing any structure. If they
  show no pattern, propose with the assumption stated and ask.
- **Trips, stays and visitors are all-day events.** Read the all-day events in a range before
  proposing a time in it, and confirm with him rather than treating the span as certain. If
  two spans contradict each other, say so and ask which is right. For where he is right now,
  load `femi-location`.
- **The Notion "Weekly Schedule Design Document"**
  (https://www.notion.so/3130290a8d0d81eb9a49ffa2610cd393) describes his Seattle schedule.
  It is not a source for current structure.

## Calendars

```bash
gog calendar calendars --no-input
```

It returns Personal (primary), two running calendars, Partiful, US holidays and a family
calendar. None is a work calendar.

- **Query only the calendars this command lists.** A feed removed from the list can keep
  answering by ID with events that are not his.
- **Partiful is a feed of invitations**, including events in other cities. An entry there is
  an invite, not a commitment.

## 🔴 Work Conflicts

**No tool can read his work calendar.** It lives on his work Google account, which is not
connected to `gog` and is not shared with the personal account. Work meetings do not appear
on Personal; the few work-looking blocks there are ones he added himself.

Until `gog calendar calendars` lists a work calendar:

1. Describe a weekday slot as "free on the personal calendar, work not checked". Never call
   it free.
2. Offer two or three candidate times and have Femi confirm which ones clear work. The
   caveat goes in your reply whether you or he will pass the times on. Create no event and
   commit no time to anyone else until he has confirmed.
3. Treat every weekday time as a possible collision. His working hours and office days are
   not recorded.

If the list does show a work calendar, include it in every free-slot search.

## Common Operations

### Read a range

```bash
gog calendar events --all --from "2026-10-06" --to "2026-10-13" \
  --all-pages --timezone America/Los_Angeles --json --no-input
```

- `--all` reads every listed calendar. Pass `primary` instead for Personal alone.
- `--to <date>` includes that whole day.
- Each event's `CalendarID` field holds the ID of the calendar it came from.
- Compare `startLocal` / `endLocal`. Imported feeds return `start.dateTime` in UTC
  (`18:00Z` = 11:00 AM PDT), and `--timezone` converts only the `*Local` fields.
- All-day events carry `start.date` and an exclusive `end.date`.
- Find free slots by reading events, not with `gog calendar freebusy`. Free/busy omits
  most trip and visitor spans (they are marked free) and reports UTC only.

### ⚠️ Always pass `--all-pages`

`gog calendar events` defaults to **`--max 10`**. A truncated result is indistinguishable
from an empty calendar — you will silently conclude that events don't exist. Measured
Aug 12, 2026: a three-week query returned 10 events and appeared to show *no travel*,
when the same range with `--all-pages` returned 29 including a full six-leg itinerary.

### Push today's schedule back (running late)

1. Find today's events:
```bash
gog calendar events primary --today --all-pages --json --no-input
```

2. Update each event by ID. For a recurring event, use the instance ID (it carries a date
   suffix), not the series ID:
```bash
gog calendar update primary <eventId> \
  --from "2026-10-07T08:00:00-07:00" --to "2026-10-07T08:30:00-07:00" \
  --force --no-input
```

3. Key rule: **fixed-time commitments stay where they are** (appointments, plans with other
   people, climbing, anything with a booked start). Push the self-planned blocks ahead of
   them, and compress or skip the flexible ones.

4. Blocks safe to compress/skip: buffer, free time, messages, planning
5. Blocks NOT to compress: skincare (wait times are real), work meetings, climbing, social
   plans, calls

Use the UTC offset in force on the event's date: `-07:00` during PDT, `-08:00` during PST.

### Skip a recurring event this week only

Delete the single instance, not the series:
```bash
gog calendar delete primary <instanceId> --scope=single \
  --original-start "2026-10-11T19:00:00-07:00" --force --no-input
```

### Add a one-off event

```bash
gog calendar create primary \
  --summary "Event Name" \
  --from "2026-10-08T18:00:00-07:00" --to "2026-10-08T19:00:00-07:00" \
  --event-color 6 --force --no-input
```

### Modify a recurring event permanently

Update the base event (no date suffix in ID):
```bash
gog calendar update primary <baseEventId> \
  --from "2026-10-11T19:30:00-07:00" --to "2026-10-11T19:40:00-07:00" \
  --force --no-input
```

## Color Coding

| Color ID | Color   | Use For |
|----------|---------|---------|
| 9        | Blue    | Work, Deep Work |
| 10       | Green   | Exercise (run, bike, climbing, gym) |
| 2        | Teal    | Commute, transit, travel legs |
| 6        | Orange  | Social (dinner, calls, plans with friends) |
| 11       | Red     | Strict/important (milestones, hard deadlines) |
| 5        | Yellow  | Chores, errands, grocery, meal prep |
| 3        | Purple  | Personal routine (skincare, shower, dress) |
| 7        | Cyan    | Free time, buffer, lunch, messages |
| 8        | Gray    | Sleep |

Events he adds himself are usually uncolored. Color the ones you create.

## Event Granularity

Femi wants **every block as its own event** — NOT consolidated. "Brush teeth" is one event,
"Shower" is another, "Dress" is another. When creating new events, match this granularity.

## Hard Rules

- **Rideshare only when necessary.** Plan around his bike, transit or his car. Don't default
  to Uber/Lyft.
- **Doesn't drink coffee.** Tea.
- **No meds on weekends.** Saturday and Sunday events say "Dress" not "Dress + meds."
- **No PhD events.**
- **Mornings and weekends carry the demanding work.** Evenings after work are low-energy:
  put exercise, cooking and routines there, not deep work.
- **Climbing pattern:** 2h climb → 15m stretch → 15m pack up → 45m dinner → travel home
- **Dinner after climbing = 45 min.** Not longer.
- **ADHD buffer: 15-20 min max.** More = phone trap. Less = cascade failure.
- **No vague blocks.** "Free time (2 hrs)" is a paralysis trap for ADHD without meds. Every
  block needs either a specific activity OR a short menu of concrete options in the
  description (e.g., "Pick one: bike ride / personal project / read at a cafe / call a
  friend"). Especially on weekends (no meds). Load `femi-things-to-do` for options near him.

## Shower and Skincare Order

- **One shower per day, after the workout.** Two workouts in a day = two showers.
- **No-workout days default to a night shower**, before PM skincare.
- **Skip the night shower only if the next morning has a workout.** That shower is the
  day's shower.
- **Body skincare follows the shower.** AmLactin + Relumins + SPF go on clean skin: in the
  morning on morning-shower days, after the shower on night-shower days. Never schedule
  body products without a shower first.

## Not Recorded — Ask Femi, Don't Guess

Neither `USER.md` nor the calendar records these. Ask before building anything that
depends on one:

- Working hours and office days
- How he gets to the office and how long it takes
- Which climbing gym he uses and on which days (`USER.md` has the session pattern and his
  membership status only)
- Which gym club he uses and on which days (`USER.md` has the membership only)
- Wake and bedtime targets
- Standing weekly commitments (family calls, recurring social plans)

When he answers, the fact goes in `USER.md`. Add a rule here only if it changes how events
are built.
