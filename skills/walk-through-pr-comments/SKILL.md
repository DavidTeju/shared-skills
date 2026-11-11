---
name: walk-through-pr-comments
description: Talk the user through every open review comment on their PR or PR stack, one comment at a time, for a reader with ADHD. For each comment, trace the call stack to judge whether it is valid, whether the PR introduced it or master already had it, the proposed fix and its cost, and how much it matters. Use when the user says "walk me through the PR comments", "talk me through each comment", "look at the comments on my PRs", "go through the review", or mentions ADHD while asking about review feedback. It triages and explains only; it changes no code and posts no replies until the user asks.
---

# Walk Through PR Comments

The user has ADHD and wants to understand the review feedback well enough to decide what to do. Get each verdict right, then present the verdicts so the user can take them one at a time.

This skill explains. Code changes and GitHub replies wait until the user asks for them.

## For each comment, answer

- **Valid?** Is the claim true at the PR's current tip?
- **Ours?** Did this PR or stack introduce it, or does master already behave this way?
- **Fix:** what you propose, and what it costs.
- **Importance:** how much it matters, and why.

Trace the call stack for every comment before answering. If a comment claims something isn't done, such as cleaning, validation or error handling, check that no other layer of the stack does it before proposing to add it. Tie each verdict to a concrete scenario: what triggers it and what goes wrong. If the reviewer's suggested fix wouldn't work, say why.

## Presenting it

- Put the full walkthrough in a file, and keep the chat to what needs the user's attention now. Lead with the outcome, then the most important comment, then the decisions the user owns, each with options and their costs.
- Order comments by importance. Number them once and keep those numbers for the whole conversation.
- Answer first in every section and bullet. Use one idea per bullet and short sentences.
- Restate a claim before judging it, so the user doesn't have to remember it from earlier.
- When the user stops to ask "wait, why?", answer that first, then return to where you were.
