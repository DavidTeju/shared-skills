---
name: beeper
description: Cross-platform messaging CLI for Beeper Desktop. Access iMessage, WhatsApp, Instagram, LinkedIn, Telegram, Signal, Discord, Slack, and more from the terminal. Use when the user asks about messages, wants to search conversations, check unread, or send messages.
---

# beeper

**Always use the wrapper, never `beeper-desktop-cli` directly.**

The wrapper lives at `/Users/davidtejuosho/projects/personal_assistant_claude/scripts/beeper` — that is the **repo root**, NOT this skill's directory. `.claude/skills/beeper/` contains only this SKILL.md; there is no `scripts/` inside it. Invoke it as `./scripts/beeper ...` from the repo root.

`beeper` is a **zsh alias** (defined in `~/scripts/lib/aliases.sh`), not a binary on `$PATH`. It works fine in Femi's interactive terminal, but aliases do not load in non-interactive shells — so an **agent running commands through a non-interactive `/bin/bash` tool will get "command not found"** for a bare `beeper`. Agents must call the explicit path `./scripts/beeper` (or use `zsh -ic '...'`).

The wrapper enriches iMessage phone numbers with contact names, does smart chat search across all scopes, and auto-loads the access token. Implementation details: `<repo-root>/scripts/README-beeper.md`.

Requires Beeper Desktop running locally with API enabled (Settings > Developers).

## Auth Setup

1. Open Beeper Desktop → **Settings → Developers**
2. Ensure **Beeper Desktop API** is toggled on
3. Click the **"+"** next to **"Approved connections"** to generate an access token
4. Token is in `~/scripts/.env` as `BEEPER_ACCESS_TOKEN` (loaded by `~/.zshrc`)

To validate a token: `curl -X POST http://localhost:23373/oauth/introspect -d "token=<token>&token_type_hint=access_token"`

## Finding Chats

### Search by person name

```bash
# Find all chats with someone — works across ALL platforms including iMessage
beeper chats search --query "Lili"

# DMs only
beeper chats search --query "Lili" --type single

# Group chats only
beeper chats search --query "climbing" --type group
```

**What to expect:** Searching by name finds chats on every platform — Instagram, WhatsApp, AND iMessage. iMessage DMs show up with the contact's name (e.g. "Lili ❤️") even though Beeper stores them as phone numbers internally.

### Search by topic/keyword

```bash
beeper chats search --query "climbing"
beeper chats search --query "dinner" --type group
```

### Filter chats

```bash
# By inbox type
beeper chats search --inbox primary --max-items 20

# Unread only
beeper chats search --unread-only true

# By time range
beeper chats search --last-activity-after "2026-02-01T00:00:00Z"

# By account (e.g. just WhatsApp)
beeper chats search --account-id <accountId>
```

### Get specific chat

```bash
beeper chats retrieve --chat-id <chatId>
```

### List recent chats

```bash
beeper chats list
beeper chats list --max-items 20
```

## Finding Messages

```bash
# Search across all chats
beeper messages search --query "lunch"

# Search within a specific chat
beeper messages search --chat-id <chatId> --query "address"

# Messages from others only (find unanswered stuff)
beeper messages search --query "free" --sender others

# Your own messages (find promises you made)
beeper messages search --query "should" --sender me

# Filter by date range
beeper messages search --date-after "2026-02-15T00:00:00Z" --date-before "2026-03-01T00:00:00Z"

# DMs only (skip group noise)
beeper messages search --query "tea" --chat-type single

# Messages with media
beeper messages search --media-type image
beeper messages search --media-type video
beeper messages search --media-type any

# Exclude muted/low-priority
beeper messages search --query "plans" --include-muted false --exclude-low-priority true

# List messages in a chat (newest first)
beeper messages list --chat-id <chatId>
```

### Read the whole day, not the tail

Before saying "X is free / hasn't been asked / is a good candidate", read **everything
Femi and X exchanged today**, not the last 4 messages. A `--max-items 4` tail on an
active thread is a 60-second window; the "I'm at a concert tonight" was 15 messages up.
(Sept 2 2026: suggested Jensen for ping pong; she'd said "Seeing tame impala!" 40 min
earlier and Femi had already asked her.)

- `messages list --max-items 40` and filter to today's date in Python, or
- `messages list --chat-id "iMessage;-;<phone>"` (local chat.db GUID) — the remote
  `imsg##thread:` ID caps at ~20 items and `--cursor` paging returned nothing.
- `messages search` with only date filters and no `--query` returns 0; it needs a word.

## Unified Search

Quick search across chats, participants, and messages in one call:

```bash
beeper search --query "dinner"
```

The wrapper applies the same Contacts-aware phone/social-handle expansion used by
`chats search`, so a person's saved real name can find chats whose network title is only
a username or phone number. Supplemental matches are merged into `results.chats`;
message results keep Beeper's original shape.

Use `chats search` when you only need conversations or need chat filters. Use unified
`search` when you also need matching message content.

## Sending Messages

**Always confirm with Femi before sending.**

**Re-list the thread immediately before drafting a reply.** A snapshot from earlier in the
session is stale within minutes; Femi may have replied himself. Sept 2, 2026: drafted a full
reply to Khoa from a 40-minute-old dump when Femi had already answered and the only thing
outstanding was a time.

```bash
# Send a text
beeper messages send --chat-id <chatId> --text "On my way!"

# Reply to a specific message
beeper messages send --chat-id <chatId> --text "Sounds good" --reply-to-message-id <msgId>

# Send with attachment
beeper messages send --chat-id <chatId> --text "Check this out" --attachment /path/to/file.png

# Edit a sent message
beeper messages update --chat-id <chatId> --message-id <msgId> --text "corrected text"
```

### ⚠️ A message in `messages list` is NOT proof it was delivered

`messages send` returns a `pendingMessageID` and Beeper stores the message locally
**before** the bridge confirms delivery. It then appears in `messages list` with a real
numeric `id` and `isSender: true` even if the network (Facebook especially) rejected it.
The CLI exposes no failed/pending flag; only the Beeper UI shows the red "not sent" mark.

Measured Sept 2, 2026: two Facebook messages to a new contact got ids 51896/51897 and I
reported them "confirmed delivered". Femi saw both fail in the Beeper UI. Earlier messages
in the same thread had gone through.

**The only delivery signal in the CLI is the recipient's `seen` entry.** In `messages list`
JSON, each message has `"seen": {"<participant id>": "<ts>"}`. Your own
`@tejuosho:beeper.com` entry is always there; delivery is proven only when the *other*
participant's id appears (e.g. `@facebookgo_1000…:beeper.local`). No recipient `seen` after
several minutes ≠ definitely failed, but **never report "delivered" without it.** Say
"sent, not yet seen".

Fallback when a Facebook send fails: build the profile URL from the participant id in
`chats retrieve` (`@facebookgo_<N>:beeper.local` → `https://www.facebook.com/profile.php?id=<N>`)
so Femi can send from the Facebook app directly.

**Instagram + phone numbers:** sending a text containing a phone number produces the TEXT
message *plus* a trailing `NOTICE` reading "Unsupported message. Use the Instagram app to
view." That's Instagram auto-attaching a contact card Beeper can't render, not a failure.
The TEXT message itself delivered normally (verified Sept 2, 2026, two separate threads).

## Reactions

```bash
beeper chats:messages:reactions add --chat-id <chatId> --message-id <msgId> --reaction-key "👍"
beeper chats:messages:reactions delete --chat-id <chatId> --message-id <msgId> --reaction-key "👍"
```

## Reminders

```bash
beeper chats:reminders create --chat-id <chatId> --remind-at "2026-03-10T09:00:00Z"
beeper chats:reminders delete --chat-id <chatId>
```

## Focus (open Beeper Desktop to a chat)

```bash
beeper focus
beeper focus --chat-id <chatId>
beeper focus --chat-id <chatId> --draft-text "Hey, are you free this weekend?"
```

## Accounts & Contacts

```bash
beeper accounts list
beeper accounts:contacts list --account-id <accountId>
beeper accounts:contacts search --account-id <accountId> --query "Sarah"
```

## Output Formats

All formats: `auto`, `explore`, `json`, `jsonl`, `pretty`, `raw`, `yaml`. Default is `pretty`.

```bash
beeper chats list --format json        # single JSON array
beeper chats list --format jsonl       # one JSON object per line (best for scripting)
beeper messages search --query "dinner" --format yaml
```

**What to expect:** All formats get contact enrichment — iMessage phone numbers are replaced with contact names regardless of format.

## Pagination

```bash
# First page
beeper chats list --format json
# → response includes "cursor" field

# Next page (older results)
beeper chats list --cursor <cursor> --direction before

# Newer results
beeper chats list --cursor <cursor> --direction after
```

## Shell Quoting for Chat IDs

Chat IDs contain special shell characters.

**`!` (Matrix rooms):** Use `$'...'` syntax to prevent zsh history expansion:
```bash
CHAT_ID=$'!roomId:server.com'
beeper chats retrieve --chat-id "$CHAT_ID"
```

**`##` (iMessage):** Handled automatically by the wrapper. Just pass the raw chat ID.

## Merged chats (Beeper 4.3.20+)

Beeper's UI can merge several chats for one person into a single thread. **The API does
not expose merging** — there is no merge endpoint in `/v1/spec`, and the only "merge"
hits are about *contacts* ("merged account contacts"), not chats.

Merging is **additive and UI-only**. Verified on Cynthia, Aug 12 2026:

- A new chat appears on network **`Beeper (Matrix)`** with the merged title.
- It is an **empty shell**: `participants.total: 1` (only you), and
  `GET /v1/chats/{id}/messages` returns **0 messages**.
- It carries **no pointer** to its components — no `mergedChats`/`components` field.
- The component chats are **unchanged and still readable** under their own IDs.

**So: read the component chats, never the merged one.** Reading the merged chat returns
nothing and looks exactly like an empty thread.

## Cross-checking against chat.db (ground truth for iMessage)

Beeper and `~/Library/Messages/chat.db` **disagree in both directions** — neither is a
strict superset. Measured Aug 6 2026:

| Contact | chat.db | Beeper |
| ------- | ------- | ------ |
| Ekta | 1154 | 957 |
| Yosif | 2923 | 2018 + 93 + 5 (**3 separate chats**) |
| Quinn | 1137 | **1354** |
| Gabby climbing | 71 | **78** |

Two causes, both verified:

1. **Beeper splits one person across multiple chats by service** (iMessage vs SMS vs RCS).
   Yosif has 3 chats, Ezra Ford has 2. **Reading a single chat can silently miss messages** —
   always check whether `chats search` returned more than one chat for the same person and
   sum them.
2. Beeper counts tapbacks/events differently, so raw totals never line up exactly.

**Beeper is not laggy.** A thread that showed 2 messages and later showed 12 had simply
received 10 new messages in between — verified against chat.db timestamps. Don't assume
missing messages mean stale sync; check the timestamps first.

**`_messageCount` / `_lastMessageDate` are wrapper-added, and used to lie.** Until
Aug 12 2026 `merge_chats` kept one chat per phone number, so split threads collided and
the busy thread's stats were stapled onto the quiet one — Cynthia's 7-message SMS thread
reported 775 messages. Fixed; regression tests in `scripts/beeper_merge_chats_test.py`.
Still worth spot-checking against chat.db before reporting "last talked on <date>".

For authoritative iMessage/SMS history (e.g. "have I *ever* messaged this number?"),
query chat.db directly — see the `macos-messages-contacts-access` skill. Full Disk Access
is already granted on this machine.



## Starting a NEW conversation (no existing chat)

`chats create` exists (`--mode create|start`), so Beeper *can* open new chats — but check
the target network first:

**iMessage is readable but NOT a connected account.** `accounts list` returns only 6
(matrix, facebookgo, instagramgo, linkedin, telegram, whatsapp). iMessage chats carry
`accountID: imessage_*` and are fully readable, yet iMessage is absent from `accounts list`,
so there's no valid `--account-id` to create an iMessage chat on. For a phone number with
no existing thread, Beeper is a dead end.

Use the macOS `sms:` URL scheme instead — it **stages an unsent draft** for review rather
than sending:

```bash
python3 -c "
import urllib.parse
body = '''line one
line two'''
print('sms:+15555551234&body=' + urllib.parse.quote(body))
"
open "sms:+15555551234&body=<encoded>"
```

Verify it landed (and that nothing sent) by reading the draft back:

```bash
plutil -p ~/Library/Messages/Drafts/Pending/recipients.plist   # → the number
python3 -c "
import plistlib
d=plistlib.load(open('$HOME/Library/Messages/Drafts/Pending/composition.plist','rb'))
print(str(plistlib.loads(d['text']))[:600])"
```

⚠️ **`Drafts/Pending` is a single slot.** Opening a second new-conversation compose window
clobbers the first draft. Stage one, let Femi send it, then stage the next.

⚠️ **An empty `Drafts/Pending` does NOT mean staging failed.** The draft lives in memory
until Messages flushes it, and it is *deleted the moment the message is sent*. Observed:
a draft looked "missing" because Femi had already sent it seconds earlier from another
Space. Before concluding a draft failed, check chat.db for a matching sent message.

⚠️ Messages may open on a **different Space**, so `screencapture` can show an unrelated app.
That is not evidence the draft failed — read the plist or chat.db instead.

## Staging a draft in an EXISTING chat

Prefer this over sending outright when Femi wants to review:

```bash
beeper focus --chat-id <chatId> --draft-text "..."
```

`messages send` transmits immediately — always confirm with Femi first.

## Gotchas

- **Wrapper path:** it is `<repo-root>/scripts/beeper`, not `.claude/skills/beeper/scripts/beeper`. Bare `beeper` is a zsh alias that only resolves in interactive shells — agents on non-interactive bash must use the explicit path.
- `--query` is **literal token matching**, not semantic. Use single words ("dinner" not "dinner plans"). Multiple words = ALL must match.
- **⚠️ An empty search result is usually a bug in the calling script, not a real absence.**
  Verified Aug 8 2026: `chats search --query "Nishi"` **works** and returns her iMessage thread.
  It looked empty only because the caller piped output through `except: sys.exit()`, hiding a
  rate-limit error from looping many searches back-to-back. Parse defensively, print the raw
  text on failure, and `sleep` between bulk searches.
- **`message.text` is often NULL on modern macOS** — the body lives in the `attributedBody`
  blob. Querying chat.db for `text` alone returns blank rows and makes a populated thread look
  empty.
- **Don't pass `--scope` to `chats search`** unless you specifically want to restrict results. Without it, the wrapper searches titles + participants + reverse phone lookup automatically. The raw CLI's default scope is unreliable.
- `beeper messages search` searches message **content**. `beeper chats search` searches chat **titles/participants**.
- Beeper Desktop must be running locally — the CLI hits `localhost:23373`.
- **`--limit` is NOT a result cap** — it's a page size (how many per API request). Use `--max-items` to cap total results. `--limit 5` will paginate through ALL results in batches of 5, never terminating. `--max-items 5` returns exactly 5 results and stops.
- `--debug` flag shows raw HTTP requests/responses for troubleshooting.
