---
name: beeper
description: Cross-platform messaging CLI for Beeper Desktop. Access iMessage, WhatsApp, Instagram, LinkedIn, Telegram, Signal, Discord, Slack, and more from the terminal. Use when the user asks about messages, wants to search conversations, check unread, or send messages.
---

# beeper

**Always use the wrapper, never `beeper-desktop-cli` directly.** A second, upstream CLI is
installed as `beeper-new` for the commands the wrapper lacks; see
[Upstream CLI: `beeper-new`](#upstream-cli-beeper-new) for when to reach for it.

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

## Upstream CLI: `beeper-new`

Beeper replaced the Stainless-generated `beeper-desktop-cli` (v0.3.0, abandoned) with a
hand-written CLI, [`beeper/cli`](https://github.com/beeper/cli). It is installed here as
**`beeper-new`**, not as `beeper`, and the wrapper still runs on the old binary. Decision and
trial evidence: `<repo-root>/workspace/archive/past_tasks/beeper-cli-upgrade-2026-09-07.md`.

**Install layout (do not "fix"):** `brew install beeper/tap/cli` then `brew unlink cli`, with
`/opt/homebrew/bin/beeper-new -> /opt/homebrew/opt/cli/bin/beeper`. It is unlinked on purpose:
a linked install puts a raw `beeper` on `$PATH`, and in a non-interactive shell (where the
`beeper` alias does not load) that would silently replace the wrapper with a contact-blind CLI.
**After `brew upgrade cli`, run `brew unlink cli` again** and confirm
`ls /opt/homebrew/bin/beeper` fails.

**Auth:** reads `BEEPER_ACCESS_TOKEN` from the environment. Run
`set -a; . ~/scripts/.env; set +a` first. No `beeper-new setup` is needed.

### Use `beeper-new` for

| Need | Command |
| ---- | ------- |
| Chat state | `chats pin\|unpin\|mute\|unmute\|mark-read\|mark-unread --chat <id>`, `chats priority --chat <id> --level inbox\|low`, `chats rename --chat <id> --title …` |
| One message + surroundings | `messages show --chat <id> --id <msgId>`, `messages context --chat <id> --id <msgId> --before 5 --after 5` |
| Delete a message | `messages delete --chat <id> --id <msgId> [--for-everyone]` |
| Media sends | `send file\|sticker\|voice --to <id> --file <path>` |
| Live events | `watch --json` (NDJSON: `chat.upserted`, `message.upserted`, …; `--chat <id>` to narrow) |
| Bulk export | `export --chat <id> --out <dir>` (resumable; JSON + Markdown + HTML + attachments) |
| Raw endpoint | `api get /v1/labels --json`, `api request PATCH /v1/chats/<id> --body '{…}'` |

Always add `--json` when scripting; the envelope is `{"success": bool, "data": …, "error": …}`.
Add `--read-only` while exploring; it refuses every mutating command.

### Never use `beeper-new` for

Verified 2026-09-08 against the wrapper on the same Beeper Desktop (4.3.89):

| Task | `beeper-new` | Wrapper |
| ---- | ------------ | ------- |
| Find an iMessage contact by name (`Lili`) | ❌ not returned at all; the thread is titled `+1 425-449-0855` | ✅ first result, titled `Lili` |
| Contact names on iMessage senders | ❌ phone numbers | ✅ names |
| Groups a person is in | ❌ `chats search` is titles-only, no `--scope` | ✅ participants pass |
| Pre-bridge iMessage history | ❌ | ✅ chat.db merge |
| Output formats | `--json` only | json, jsonl, pretty, yaml, raw |

Get chat IDs from the wrapper, then hand them to `beeper-new`.

### Gotchas specific to `beeper-new`

- **`--chat` / `--to` accept "search text" and that is a footgun.** `--chat Lili` returned
  "Ambiguous chat" listing ellie hwang, Shalini Lunia, … and not Lili. Always pass an exact
  chat ID; never rely on the selector to find a person.
- `imsg##thread:…` IDs work as-is. No `##` encoding workaround is needed (that was an
  old-CLI bug).
- `--limit N` **is** the result cap here (default 20), the opposite of the old CLI's page-size
  meaning that the wrapper rejects.
- `messages search` exits 2 when given neither a query nor a filter flag.
- **Sending a file to an iMessage chat:** use `send file`; the wrapper's
  `messages send --attachment <path>` rejects a plain path. On iMessage, `--caption` is
  dropped and the file arrives renamed (`FILE_<n>.pdf`), so send the text separately with
  the wrapper. `--wait` can fail with `404 Message not found` after a successful delivery,
  and `--wait-timeout` takes an integer: check chat.db (`is_delivered`,
  `cache_has_attachments`) before resending.
- ~0.8 s per invocation (Node startup) versus ~0.08 s for the old binary. Fine for one-off
  commands; do not loop it over hundreds of chats.
- Exit codes: 2 usage, 3 auth, 4 target not ready, 5 selector matched nothing, 6 ambiguous.
- **Labels:** `api get /v1/labels` lists them and `api get '/v1/chats/search?labelID=…'`
  filters by one. There is **no create-label endpoint** in the Desktop API (spec v5.0.0) and
  no `chats label` command. Femi had zero labels defined as of 2026-09-08.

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

### Sending to Femi as Ori

Use `<repo-root>/scripts/ori-message send --id <unique-id>` with the message on stdin
when the task is to contact **Femi from Ori's separate identity**. Normal Beeper sending
uses Femi's account and therefore does not solve the self-message notification problem.
The sender loads its own credentials; never print or copy its token into a prompt.
Reuse the same id and exact text after an uncertain result. `accepted` is a server
receipt, not proof of a phone notification.

The active encrypted DM is `!MLgizvgq2JSwNbighLhXcidteyacv1iQ_MbvF4SBiJM`
(local chat `13442`, title **Ori**, type `single`). The **Ori setup tests** group is archived;
do not send there. Read the active chat through this skill when Femi asks about replies.
No automatic listener or heartbeat is installed.

Setup, migration and verification: `<repo-root>/workspace/systems/ori-messaging/README.md`.
This is Ori speaking to Femi, so the attribution line for messages sent on Femi's behalf
to other people does not apply. Follow the current task's authorization for sending.

### Sending on Femi's behalf

**Always confirm with Femi before sending.**

**Re-list the thread immediately before drafting a reply.** A snapshot from earlier in the
session is stale within minutes; Femi may have replied himself. Sept 2, 2026: drafted a full
reply to Khoa from a 40-minute-old dump when Femi had already answered and the only thing
outstanding was a time.

**Send and watch with Beeper's chat ID, never the local one.** A result marked
`"_source": "local"` carries the chat.db GUID (`iMessage;-;+1…`), which reads fine but
fails a send with `404 Chat not found`. Get the sendable ID (`imsg##thread:…` or
`!…:beeper.local`) from `chats search --query "<name>"` and check its participant's number.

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
- The component chats are **unchanged and still readable** under their own IDs, but
  `chats search` can return only the shell and hide them (Siji's Instagram thread,
  Oct 11 2026).
- The raw chat object lists its components in `merge.chatIDs`; the wrapper's output drops
  that field. Get it with `beeper-new api get "/v1/chats/<url-encoded id>" --json`
  (encode `!` as `%21` and `:` as `%3A`).

**So: read the component chats, never the merged one.** Reading the merged chat returns
nothing and looks exactly like an empty thread. A shell whose `lastActivity` is newer than
every chat you have read means a component is still unread.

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
no existing thread, Beeper cannot send the first message.

**When the send is already approved**, send the first text through Messages with the text
as an argument (no shell quoting of the body):

```bash
osascript - "$msg" <<'OSA'
on run argv
	tell application "Messages"
		send (item 1 of argv) to participant "+15555551234" of (1st account whose service type = iMessage)
	end tell
end run
OSA
```

That creates the thread, which Beeper then lists as `imsg##thread:…` (find it with
`messages search` on a word from the text). Send **images and files** through
`beeper-new send file --to <that id>`. When Beeper cannot (it drives Messages' window, which
the lock screen stops), Messages' AppleScript sends a real attachment only of a file under
its own Attachments folder, passed as an alias: copy it to
`~/Library/Messages/Attachments/<folder of your own>/` and `send ((POSIX file "<copy>") as
alias) to …`. A plain `send (POSIX file …)` of a file anywhere else returns success and
chat.db marks the message delivered, but with no `attachment` row: the recipient gets an
empty bubble. Messages keeps pointing at the copy, so never delete or overwrite it. Confirm
any file send in chat.db: `cache_has_attachments = 1` and an attachment with
`transfer_state = 5`.

**When Femi wants to review first**, use the macOS `sms:` URL scheme, which **stages an
unsent draft** rather than sending:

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

## Real screenshots of a conversation

When Femi asks for screenshots of messages he means captures of the real app, never an image
rendered from chat.db. The route that worked on October 6, 2026:

- **Permission:** `screencapture` runs as `com.anthropic.claude-code`, which has its own Screen
  Recording entry, separate from the Claude desktop app. A capture that shows only the wallpaper
  means that entry is off. Femi turns it on in System Settings; no restart is needed.
- **Phone-size window:** resize the Beeper window to 430×900 with System Events. It collapses to a
  single conversation pane. Capture with `screencapture -x -o -l <windowID>`.
- **Opening a chat:** `POST /v1/focus` works for Matrix-style IDs (`!…:beeper.local`), and its
  `messageID` jumps to a message. It fails with an "Invalid deep link" toast for every
  `imsg##thread:` chat, whatever the encoding. For those, post Cmd+K to Beeper's pid, type the
  contact name and press Return. Only chats already loaded in Beeper's list appear, so threads
  that went quiet years ago are missing, and message search covers loaded messages only.
- **Scrolling:** PageUp does nothing. Post scroll-wheel events with the pointer over the window,
  then park the pointer outside it before capturing, or hover icons land in the shot.
- **Old iMessage threads:** use Messages.app. `open "imessage://+1…"` opens a one-to-one thread and
  `open "sms://open?groupid=<chat.group_id>"` opens a group. Crop off the 321 pt sidebar. Its main
  window reports subrole `AXDialog` after a URL open, so select it by size.
- **Date each capture from its own date chips:** OCR every capture (Vision
  `VNRecognizeTextRequest`) and read the centred date chips. The span ends at the last chip with a
  message under it. It starts at the first chip, or, when messages sit above that chip, at the
  thread's previous active day in chat.db. Matching message text to chat.db dated 21 of 55 Beeper
  captures wrongly: reply quotes and short messages ("Thank you") match older messages, and
  photo-only tails match nothing. Messages.app prints a full timestamp header per cluster, and
  text matching was right for all 14 of those.
- **Redact:** black out phone numbers and home addresses from the OCR boxes before the images
  leave the machine.
- Put Beeper and Messages back to their original size and chat afterwards.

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
- **Don't pass `--scope` to `chats search`** unless you specifically want to restrict results. Without it, the wrapper searches titles + participants + reverse phone lookup automatically. The API's default scope is `titles` only, which misses group chats a person is in.
- `beeper messages search` searches message **content**. `beeper chats search` searches chat **titles/participants**.
- Beeper Desktop must be running locally — the CLI hits `localhost:23373`.
- **`--limit` is NOT a result cap** — it's a page size (how many per API request). Use `--max-items` to cap total results. `--limit 5` will paginate through ALL results in batches of 5, never terminating. `--max-items 5` returns exactly 5 results and stops.
- `--debug` flag shows raw HTTP requests/responses for troubleshooting.
- **Never truncate an ID you might reuse.** iMessage thread IDs can run to 56 hex characters
  after `imsg##thread:`. Slicing a `chatID` to fit a printed table, then sending to it,
  fails with `TOOL_EXECUTION_ERROR` on `getChat`/`listMessages`, which looks like a broken
  bridge. Print IDs whole and shorten only display text.
- **The wrapper's iMessage `id` can be a contact label, not a Beeper ID.** For a person-name
  search it may print `iMessage;-;+1…` as `id`; sending to it returns `Chat not found`. Use
  the `imsg##thread:…` ID from `messages search` results or the person's other chat entries.
- **Before calling a chat broken, read Beeper's log:**
  `grep '<chat id>' ~/Library/Application\ Support/BeeperTexts/logs/platform-imessage.log`.
  `couldn't recover original chat id` means the ID you passed is wrong, not that the thread
  is unreadable.
