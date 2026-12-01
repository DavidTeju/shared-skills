---
name: femi-calendar
description: |
  Manage Femi's Google Calendar schedule. Use when:
  (1) adjusting today's schedule (running late, skipping something, pushing blocks),
  (2) adding, moving or skipping events, (3) finding a free slot or checking conflicts,
  (4) checking what's on the calendar.
  Contains the Composio calendar calls, which account and calendars to query, how to
  handle work conflicts, color codes, and his scheduling rules.
author: Ori
---

# Femi's Calendar Management

## Quick Reference

**Tool:** Composio `googlecalendar` toolkit. Load the `composio-cli` skill first.
**Accounts:** two connections, personal and work, and the default between them is not
stable, so **every call names its account**. The selectors are in `USER.md` under
"Composio CLI". CLI: `composio execute <SLUG> --account <selector> -d '{…}'`. Script: pass
`{ account: "<selector>" }` as the third argument to `execute()` inside `composio run`.
The examples below use `<personal>` and `<work>` for them.
Reads of more than a handful of events go through `composio run`, which keeps the
response in memory; a large `execute` result is spilled to a world-readable temp file.
**Calendar ID:** `primary` resolves to that account's own calendar.
**Timezone:** America/Los_Angeles (PST/PDT). Pass `timeZone: "America/Los_Angeles"` on
every read; the response then carries local offsets for every calendar, including the
Partiful import feed.
**Where he lives, works and trains:** `USER.md` in the personal-assistant repo. This skill
holds calendar mechanics and scheduling rules only; read those facts there.

## What the Calendar Holds

- **No recurring weekly structure.** Work hours, commute, gym and climbing are not recurring
  events. The recurring entries are household reminders, a monthly group ride and birthdays.
  His working hours, climbing days and wake and bedtime are in `USER.md`; build around them
  even though the calendar does not show them (see The Weekly Frame).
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
composio execute GOOGLECALENDAR_LIST_CALENDARS --account <personal> -d '{}'
```

Personal returns Personal (primary), two running calendars, US holidays, Partiful and a
family calendar. The same call with `--account <work>` returns his work calendar (primary)
plus colleagues' calendars he has been given.

- **Query only the calendars these commands list.** A feed removed from the list can keep
  answering by ID with events that are not his.
- **Partiful is a feed of invitations**, including events in other cities. An entry there is
  an invite, not a commitment.
- **Colleagues' calendars are context, not his schedule.** Read them only when a task is
  about those people.
- **Always read an event's attendees.**

## 🔴 Work Conflicts

His work calendar is readable and writable through the work account. **Every weekday free-slot search
reads both accounts.** Measured September 2, 2026: proposing from Personal alone put a
FaceTime on top of a work lunch and a second slot on top of a team meeting.

- All-day `Office` entries and anything marked `transparency: "transparent"` are soft.
  Timed meetings with other attendees block.
- He does not attend the daily production release sync; ignore it. Other late-evening work
  entries block unless he says otherwise.
- Work events can be created, moved and deleted on the work account, under the same
  confirm-first rule as personal events. Moving one with guests sends them the update.

## Common Operations

### Read a range

```bash
composio run --log-level None '
const range = { timeMin: "2026-10-12T00:00:00-07:00", timeMax: "2026-10-19T00:00:00-07:00",
  singleEvents: true, orderBy: "startTime", timeZone: "America/Los_Angeles", maxResults: 250 };
async function readAll(calendarId, account) {
  const items = []; let pageToken;
  do {
    const r = await execute("GOOGLECALENDAR_EVENTS_LIST", { calendarId, ...range, pageToken }, { account });
    items.push(...(r.data.items ?? [])); pageToken = r.data.nextPageToken;
  } while (pageToken);
  return items.map(e => ({ calendarId, id: e.id, summary: e.summary, start: e.start, end: e.end,
    colorId: e.colorId, recurringEventId: e.recurringEventId, transparency: e.transparency }));
}
const personal = await readAll("primary", "<personal>");
const work = await readAll("primary", "<work>");
await new Promise(r => process.stdout.write(JSON.stringify({ personal, work }) + "\n", r));
'
```

- `timeMax` is exclusive: to include a whole day, end at midnight of the next day.
- Run `readAll` once per calendar you need (the Partiful and running calendars by ID from
  the list above). `GOOGLECALENDAR_EVENTS_LIST_ALL_CALENDARS` (`time_min`/`time_max`,
  `single_events`, `response_detail: "full"`) reads every calendar of one account in one
  call, but it has no page token, so use it only for short ranges.
- With `timeZone` set, every `start.dateTime` carries the local offset, import feeds
  included (`start.timeZone` may still say `UTC`; ignore it and read the offset).
- All-day events carry `start.date` and an exclusive `end.date`.
- `singleEvents: true` expands recurring series; each instance ID ends in `_YYYYMMDD` or
  `_YYYYMMDDTHHMMSSZ` and carries `recurringEventId`.
- Find free slots by reading events, not with `GOOGLECALENDAR_FIND_FREE_SLOTS`. Free/busy
  omits most trip and visitor spans (they are marked free).

### ⚠️ Always follow `nextPageToken`

A page is at most `maxResults` events, and the API may return fewer than that even when
more exist. A truncated result is indistinguishable from an empty calendar: you will
silently conclude that events do not exist. Measured August 12, 2026 with the previous
tool: a three-week query capped at 10 events appeared to show *no travel*, when the full
read returned 29 including a six-leg itinerary.

### Push today's schedule back (running late)

1. Find today's events with the range read above, `timeMin` at local midnight today and
   `timeMax` at local midnight tomorrow.

2. Update each event by ID. For a recurring event, use the instance ID (it carries a date
   suffix), not the series ID:
```bash
composio execute GOOGLECALENDAR_PATCH_EVENT --account <personal> \
  -d '{ calendar_id: "primary", event_id: "<eventId>",
        start_time: "2026-10-07T08:00:00", end_time: "2026-10-07T08:30:00",
        timezone: "America/Los_Angeles" }'
```

3. Key rule: **fixed-time commitments stay where they are** (appointments, plans with other
   people, climbing, anything with a booked start). Push the self-planned blocks ahead of
   them, and compress or skip the flexible ones.

4. Blocks safe to compress/skip: buffer, free time, messages, planning
5. Blocks NOT to compress: skincare (wait times are real), work meetings, climbing, social
   plans, calls

Pass times without an offset, plus `timezone: "America/Los_Angeles"`. A patch given offset
times and no `timezone` stores the event in UTC. A recurring event then repeats on UTC weekdays,
so a 10 PM `BYDAY=TU,TH` series lands on Monday and Wednesday nights. Read the instances back
after patching a series.

### Skip a recurring event this week only

Delete the single instance, not the series. The instance ID comes from a `singleEvents`
read, or from `GOOGLECALENDAR_EVENTS_INSTANCES` (`calendarId`, `eventId` of the series):
```bash
composio execute GOOGLECALENDAR_DELETE_EVENT --account <personal> \
  -d '{ calendar_id: "primary", event_id: "<instanceId>" }'
```

### Add a one-off event

Confirm with Femi first (repo rule). Create, then patch colour and guests in one call:

- `GOOGLECALENDAR_CREATE_EVENT` has no colour field.
- Its `create_meeting_room` defaults to true, which attaches a Meet link to a dinner.
- It always adds Femi as a guest who has not replied, even with `attendees: []`, so Google
  shows the block as an invitation ("Going?", "1 awaiting"). `attendees: []` on
  `GOOGLECALENDAR_PATCH_EVENT` removes him. Leave it out only for an event with real guests.
- **Any known place goes in `location`**, never only in the description; Google Maps and
  travel-time alerts read that field. If the place is undecided, put the likeliest one there
  and say in the description that it may change.
```bash
composio run --log-level None '
const account = "<personal>";
const created = await execute("GOOGLECALENDAR_CREATE_EVENT", {
  calendar_id: "primary", summary: "Event Name", location: "<address>",
  start_datetime: "2026-10-08T18:00:00", end_datetime: "2026-10-08T19:00:00",
  timezone: "America/Los_Angeles", create_meeting_room: false }, { account });
const id = created.data.id ?? created.data.response_data?.id;
await execute("GOOGLECALENDAR_PATCH_EVENT", { calendar_id: "primary", event_id: id, color_id: "6", attendees: [] }, { account });
console.log(JSON.stringify({ id, link: created.data.htmlLink ?? created.data.response_data?.htmlLink }));
'
```
All-day: `start_date` and an exclusive `end_date` (`YYYY-MM-DD`) instead of the datetimes.

### Modify a recurring event permanently

Update the base event (no date suffix in ID; it is the instance's `recurringEventId`):
```bash
composio execute GOOGLECALENDAR_PATCH_EVENT --account <personal> \
  -d '{ calendar_id: "primary", event_id: "<baseEventId>",
        start_time: "2026-10-11T19:30:00", end_time: "2026-10-11T19:40:00",
        timezone: "America/Los_Angeles" }'
```

## Color Coding

`color_id` values for `GOOGLECALENDAR_PATCH_EVENT` (`GOOGLECALENDAR_COLORS_GET` lists them):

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

## Event Granularity and Durations

Femi wants **every block as its own event** — NOT consolidated. "Brush teeth" is one event,
"Shower" is another, "Dress" is another. When creating new events, match this granularity.

Size each block to how long the task takes him, not how fast it could be done:

- **No block is shorter than 10 minutes.** Nothing he does takes 5 minutes.
- **Wake up, brush teeth and face skincare take 30 minutes together** (10 each).
- When a duration is a guess, round up and tell him which estimates are guesses.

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

## The Weekly Frame

These hold whether or not the calendar shows them. Times are in `USER.md`.

- **Weekdays are office days.** Inside working hours he is at the office: offer calls in gaps
  between work meetings, and ask before placing anything that needs him somewhere else.
- **He bikes to and from the office.** Morning blocks end in time for the ride in, and a
  weekday morning plan elsewhere needs the ride from there to the office after it.
- **He sometimes stays late.** Confirm a plan that starts soon after the end of the work day,
  and measure travel to it from the office, not from home.
- **Climbing evenings follow the climbing pattern** (Hard Rules) after work on his climbing
  days. Use the gym in `USER.md`; it is provisional until he chooses one.
- **Wake and bedtime bound the day.** Nothing goes before wake-up or after bedtime, and the
  evening routine (shower, PM skincare, teeth) ends by bedtime.

## Travel Times

**Every trip time comes from a routing query, never an estimate.** Query Google's Routes
API with the real endpoints, mode and departure time, and give him the result: the total,
plus line and departure for transit. Commute times Femi has stated in `USER.md` count as
measured. If the query fails, say so and ask; never fill the gap with a guess.

```bash
set -a; . ~/scripts/.env; set +a
curl -sS -X POST https://routes.googleapis.com/directions/v2:computeRoutes \
  -H "Content-Type: application/json" -H "X-Goog-Api-Key: $GOOGLE_MAPS_API_KEY" \
  -H "X-Goog-FieldMask: routes.duration,routes.legs.steps.travelMode,routes.legs.steps.transitDetails" \
  -d '{"origin":{"address":"<from>"},"destination":{"address":"<to>"},
       "travelMode":"TRANSIT","departureTime":"2026-10-29T17:00:00-07:00"}'
unset GOOGLE_MAPS_API_KEY
```

- `travelMode` is `TRANSIT`, `BICYCLE`, `WALK` or `DRIVE`. Use the mode he will actually take.
- `DRIVE` with a `departureTime` also needs `"routingPreference":"TRAFFIC_AWARE"`; without it
  the API returns 400. Add parking time on top and say how much you added.
- Rail only (BART, Muni Metro): `"transitPreferences":{"allowedTravelModes":["RAIL"]}`.
- `duration` is a seconds string (`"1131s"`); transit stop times are UTC.
- Ask only when an endpoint or the travel mode is still unknown after checking context.

## Not Recorded — Ask Femi, Don't Guess

Neither `USER.md` nor the calendar records these. Ask before building anything that
depends on one:

- Standing weekly commitments (family calls, recurring social plans)

When he answers, the fact goes in `USER.md`. Add a rule here only if it changes how events
are built.
