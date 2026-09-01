---
name: facebook-group-corpus-collection
description: Use when collecting a time-bounded corpus of posts or comments from authenticated Facebook groups through browser automation.
---

# Facebook Group Corpus Collection

## Overview

Facebook search is ranked, virtualized, and nondeterministic. Use chronological feeds as the
primary source and prove coverage with fixtures, repeated runs, and a final delta.

## Collection Invariant

```text
chronological_set = every non-featured post in the time window
supplemental_set   = additional IDs from repeated search + direct links
raw_corpus         = chronological_set UNION supplemental_set
```

Search keywords only add IDs. They never screen, rank, or remove chronological-feed posts.

## Browser Ownership

- **REQUIRED SUB-SKILL:** Use `playwright-real-browser-bridge`.
- One browser custodian owns the leased persistent Chrome profile.
- Other agents receive saved files; they never share the authenticated session.
- CAPTCHA is human-in-the-loop. Never bypass, rotate profiles, spoof fingerprints, or use proxies.
- Never post, react, follow, or message during collection.

## Collection Workflow

1. Record `run_started_at`, cutoff, groups, and source surfaces.
2. Open each group sequentially and select **New posts**.
3. Ignore featured/pinned posts when evaluating age.
4. Harvest visible cards at every scroll step; Facebook removes older cards from the DOM.
5. Checkpoint observations and manifest rows to disk before scrolling again.
6. Stop only when:
   - oldest non-pinned visible post is older than cutoff, and
   - three consecutive steps add zero unseen in-window IDs.
7. Sample feeds before choosing supplemental search queries.
8. Run each supplemental query repeatedly; union IDs and record marginal yield.
9. Add direct known links and mark any search/feed miss.
10. **Before any relevance decision**, expand every canonical post: `See more`, full author/post
    text, rendered date, media metadata, and availability status. Excerpts are observations, not
    classifiable records.
11. Capture all top-level comments for semantically relevant parent posts. Do not pre-filter
    comments by keywords.
12. Rerun chronological feeds for posts/comments created during analysis.

## Comment Collection

The regular chronological feed query may expose comment counts without returning comment bodies.
Do not replay the full feed merely to hydrate comments.

Verified workflow:

1. Bootstrap any accessible group-post permalink so Facebook loads
   `CommentListComponentsRootQuery.graphql`.
2. For each selected parent, derive the feedback ID as
   `base64("feedback:<post_id>")`.
3. Run `CommentListComponentsRootQuery` with
   `commentsIntentToken = CHRONOLOGICAL_UNFILTERED_INTENT_V1`.
4. Intercept the matching GraphQL network response; Relay subscription values contain fragment
   references rather than the raw comment bodies.
5. Batch parent IDs sequentially through the one browser custodian. Do not parallelize
   authenticated Facebook calls.
6. Preserve every visible top-level comment, including referral spam, bare interest, and terse
   `DM` replies. Semantic extraction decides what is actionable.
7. Record both returned visible comments and Facebook's reported count. When the reported count
   is larger, preserve the difference as an inaccessible/hidden/removed gap rather than claiming
   the thread is complete.

Generic `Messaged`, `Interested`, or referral-link comments are not automatically candidates.
After semantic extraction, a comment needs an explicit group/offer role or an independent
location, timing, budget, work, or profile fact to become an actionable lead. Keep every raw
comment even when the typed filter marks it non-actionable.

## Timestamp Rule

Raw DOM text may contain CSS-reordered decoy characters. Select the visible post-header permalink,
exclude `comment_id` links, sort rendered leaf spans by screen coordinates, and parse the visible
prefix. Never reuse an unrelated clean timestamp from a sidebar or comment.

## Coverage Validation

- Maintain known fixtures; collection fails if any current fixture is absent.
- Manually compare the first 10 non-featured chronological posts per group with the corpus.
- A zero-result group requires manual confirmation.
- Search saturation is a measured limit, not proof of completeness.
- Record group, surface, run, scroll index, observed IDs, new IDs, oldest timestamp, and stop reason.

## Output Contract

Keep immutable observation JSONL separate from expanded canonical posts and semantic output.
Search results are observations until recall is measured.

A valid collection handoff states:

```text
semantic prefilter during raw collection: no
numeric candidate cap: none
coverage owner: browser/data custodian
unknown/missed records: explicit fixture or coverage failure
```

## Common Mistakes

- Search-first collection.
- Harvesting only once after scrolling.
- Capturing only posts that already “look relevant.”
- Ignoring comments.
- Expecting Relay subscription emissions to contain raw comment bodies instead of fragment refs.
- Treating Facebook's reported comment count as the number actually returned.
- Omitting direct fixtures or the final delta.
- Treating `Recent posts` as trustworthy currentness.

## Red Flags — Stop

- "Open only posts that look housing-related."
- "Scrape once after reaching the bottom."
- "Recent posts means the date is current."
- "Comments can wait until after the shortlist."

These silently destroy recall or source completeness.
