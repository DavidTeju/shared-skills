---
name: macos-messages-contacts-access
description: |
  Access macOS Messages and Contacts programmatically without Full Disk Access. Use when:
  (1) "Operation not permitted" error accessing ~/Library/Messages/chat.db or ~/Library/Application Support/AddressBook/,
  (2) Need to read iMessage history, contacts, or chat data from terminal/scripts,
  (3) Need to SAVE or update a contact (name, phone, email, Instagram/social handle, note),
  (4) CNContactStore/CNSaveRequest write fails with a CoreData 4097 XPC error,
  (5) Full Disk Access isn't granted or isn't desirable, (6) reading the Contacts SQLite
  databases directly, where a Family Sharing child's address book must be skipped. Covers AppleScript automation
  permissions workaround, the read-vs-write permission split, and Beeper Desktop CLI as
  alternatives to direct database access.
author: Claude Code
user-invocable: false
---

# macOS Messages & Contacts Access

## Problem

Accessing macOS Messages (`chat.db`) or Contacts (`AddressBook`) databases directly from
terminal fails with "Operation not permitted" even when running legitimate scripts, because
these locations are protected by macOS privacy controls requiring Full Disk Access.

## Context / Trigger Conditions

- Running `ls ~/Library/Messages/` returns `Operation not permitted`
- Running `sqlite3 ~/Library/Messages/chat.db` fails
- Running `ls ~/Library/Application\ Support/AddressBook/` returns `Operation not permitted`
- You want to access message history or contacts without granting Full Disk Access to terminal
- Terminal app doesn't have Full Disk Access in System Settings

## Solution

### Option 1: AppleScript (Recommended for Quick Access)

AppleScript uses **Automation permissions** (different from Full Disk Access), which are
easier to grant and more granular.

**Access Messages:**
```bash
# List chat names
osascript -e 'tell application "Messages" to get name of every chat'

# Get recent messages from chats (limited API)
osascript -e '
tell application "Messages"
    set chatList to every chat
    repeat with c in chatList
        set chatName to name of c
        set msgs to messages of c
        -- Process messages
    end repeat
end tell
'
```

**Access Contacts:**
```bash
# List all contact names
osascript -e 'tell application "Contacts" to get name of every person'

# Get phone numbers
osascript -e 'tell application "Contacts" to get value of phones of every person'

# Get emails
osascript -e 'tell application "Contacts" to get value of emails of every person'
```

**First run:** macOS will prompt for Automation permission. Click "OK" to allow.

### Option 2: Beeper CLI (Recommended for Rich Access)

If Beeper Desktop is running locally:

- Provides structured access to messages across all connected platforms (iMessage, WhatsApp, Instagram, etc.)
- Offers search, filtering, and pagination
- No need for Full Disk Access or Automation permissions
- CLI: `beeper-desktop-cli` (see beeper skill for full command reference)
- Requires `BEEPER_ACCESS_TOKEN` env var

### Option 3: Full Disk Access (Direct Database) — ALREADY GRANTED on this machine

**Status (verified Aug 6, 2026): direct `sqlite3 ~/Library/Messages/chat.db` works.**
200,374 messages / 3,597 handles readable. Don't assume "Operation not permitted" — try it
first. chat.db is the **ground truth** for iMessage/SMS/RCS, so use it to answer
"have I *ever* messaged this number?" (Beeper can disagree — see the `beeper` skill).

If access is ever revoked, re-grant via System Settings → Privacy & Security → Full Disk
Access, add the terminal app, and restart it completely.

The same access opens the Contacts databases, one per account, at
`~/Library/Application Support/AddressBook/Sources/<account-id>/AddressBook-v22.abcddb`. They
answer what the APIs cannot, such as when a contact was created (`ZABCDRECORD.ZCREATIONDATE`,
seconds since 2001-01-01). **Not every source there belongs to the user.** A Family Sharing
organiser's Mac also holds each child account's address book as a *delegate* source, which
Contacts.app and `CNContactStore` hide but the files expose; reading every source once
presented a child's school friends as the user's new contacts. Skip the sources whose account
has `isChildDelegate` set to true in `~/Library/Accounts/Accounts4.sqlite`:

```python
import os, plistlib, sqlite3

def delegate_source_ids() -> set[str]:
    accounts = sqlite3.connect(os.path.expanduser("~/Library/Accounts/Accounts4.sqlite"))
    ids = set()
    for ident, value in accounts.execute(
        "SELECT a.ZIDENTIFIER, p.ZVALUE FROM ZACCOUNTPROPERTY p "
        "JOIN ZACCOUNT a ON p.ZOWNER = a.Z_PK WHERE p.ZKEY = 'isChildDelegate'"):
        if plistlib.loads(value)["$objects"][1] is True:  # NSKeyedArchiver-wrapped bool
            ids.add(ident)
    return ids
```

A source directory's name is its account's `ZIDENTIFIER`; the delegate's
`DACardDAVAccountAppleID` property names whose address book it is.

#### ⚠️ The `text` column is usually EMPTY — text lives in `attributedBody`

The single biggest trap when querying chat.db. On modern macOS, message text is stored as a
`typedstream` NSAttributedString blob in `attributedBody`, and `text` is NULL. Measured on a
real thread: **11 of 12 messages had an empty `text` column; all 12 had `attributedBody`.**

A naive `SELECT text FROM message` makes a live conversation look like a wall of blanks and
will lead you to conclude someone never replied. Always fall back to `attributedBody`:

```python
import sqlite3, os

def decode(body):
    """Extract plain text from a chat.db attributedBody typedstream blob."""
    if not body:
        return None
    try:
        i = body.index(b'NSString')
    except ValueError:
        return None
    s = body[i + len(b'NSString'):]
    j = s.find(b'\x01\x94\x84\x01+')
    s = s[j + 5:] if j != -1 else s[5:]
    if not s:
        return None
    n = s[0]
    if n == 0x81:                      # 2-byte length prefix for longer strings
        n = int.from_bytes(s[1:3], 'little'); s = s[3:]
    else:
        s = s[1:]
    return s[:n].decode('utf-8', errors='replace')

db = sqlite3.connect(os.path.expanduser("~/Library/Messages/chat.db"))
rows = db.execute("""
    SELECT datetime(m.date/1000000000 + 978307200,'unixepoch','localtime'),
           m.is_from_me, m.text, m.attributedBody, m.associated_message_type
    FROM message m JOIN handle h ON m.handle_id = h.ROWID
    WHERE h.id = ? ORDER BY m.date""", ('+15555551234',)).fetchall()

for ts, is_me, text, body, amt in rows:
    print(ts, 'ME' if is_me else 'THEM',
          'tapback' if amt else 'msg',
          text or decode(body) or '<undecoded>')
```

Notes:
- Timestamps are Apple epoch nanoseconds: `date/1000000000 + 978307200` → Unix.
- `associated_message_type != 0` means it's a tapback/reaction, not a real message.
- Match numbers with `WHERE h.id LIKE '%4098011%'` to be formatting-agnostic.
- ⚠️ **`strftime('%s',...)` returns TEXT — you MUST `CAST(... AS INTEGER)`.** SQLite compares
  TEXT and INTEGER by type class, not value, so an uncast comparison **silently returns zero
  rows with no error**. Measured Aug 11 2026: a "messages since Saturday" query returned 0
  when the true answer was **522**. Always write:

  ```sql
  WHERE m.date/1000000000 + 978307200 > CAST(strftime('%s','2026-08-08 12:00:00') AS INTEGER)
  ```

  Confirm any time-filtered query by also selecting `MAX(m.date)` unfiltered — if the newest
  message is inside your window but your filter returns nothing, the cast is the bug.
- **Sanity-check any "no results" search against a number you know has messages** before
  concluding the history is genuinely absent — an empty result is often a broken query.

## Writing to Contacts (not just reading)

**Reads and writes have different permission requirements.** A plain `swiftc`-compiled
binary using `CNContactStore` can *read* contacts with only the TCC Contacts grant, but
`CNSaveRequest` *writes* fail:

```
CoreData: error: XPC: synchronousRemoteObjectProxyWithErrorHandler: store
'.../AddressBook-v22.abcddb' encountered error: NSCocoaErrorDomain Code=4097
...
{"error":"save failed: A Core Data error occurred.","ok":false}
```

The XPC store refuses a read-write connection to an unsigned, unentitled binary. It retries
~8 times over 60s before failing, so it looks like a hang first.

**Fix: use AppleScript for writes.** Contacts.app scripting goes through Automation
permission, which the terminal already has:

```bash
osascript <<'EOF'
tell application "Contacts"
    set thePerson to make new person with properties {first name:"Jane", last name:"Doe", note:"context"}
    make new phone at end of phones of thePerson with properties {label:"mobile", value:"+1 (555) 555-1234"}
    make new social profile at end of social profiles of thePerson with properties {service name:"Instagram", user name:"janedoe"}
    save
end tell
EOF
```

`save` is required — without it the change stays in memory and is lost.

**Use `<repo-root>/scripts/save-contact`** rather than hand-rolling this. It is idempotent
(updates instead of duplicating) and supports `--id --first --last --nickname --company --note
--birthday --phone --email --address --instagram --twitter --linkedin --dry-run`. Without
`--id` it matches by phone, then name, and takes the first card with that name; when two cards
share a name, pass `--id "<UUID>:ABPerson"` (the card's `ZUNIQUEID`, or AppleScript's
`id of person`) to write exactly that one.

```bash
./scripts/save-contact --first "Jane" --last "Doe" --phone "+15555551234" \
    --instagram janedoe --note "met at conference"
```

⚠️ **Merge semantics are not uniform — this is the script's sharpest edge.**

| Flag | Behaviour on an existing contact |
| ---- | -------------------------------- |
| `--note` | **Replaces** the entire note. Read the current note and re-send it, or you silently destroy everything already recorded. |
| `--phone`, `--email`, `--address`, `--instagram`, … | **Append.** Re-running with the same value is a safe no-op, but a *changed* value is added *alongside* the old one. `--phone` compares on the last 10 digits, so the formatted form Contacts stores (`+1 (929) 837-0704`) matches a raw `+19298370704` rather than duplicating it. |
| `--first`, `--last`, `--company`, `--nickname` | Overwrite that one field. |

The asymmetry follows the underlying shapes — a note is a single string, while phones and
addresses are lists that legitimately hold several values — but it reads as inconsistent and
has caused real damage twice. Consequences to plan for:

- Updating someone who **moved** leaves them filed under both cities, and a reader may pick up
  the stale one. Delete it explicitly (see below).
- Passing `--note` to add one detail **wipes the rest of the note.** Always read first:

```bash
osascript -e 'tell application "Contacts" to get note of (first person whose name is "Jane Doe")'
```

**Always read the contact back after writing** — `get (city of addresses of P)` returns *all*
addresses, so duplicates show up immediately.

Tests: `uv run --with pytest pytest tests/save_contact_test.py`

### ⚠️ Never hand AppleScript a `date "YYYY-MM-DD"` string

`date` coerces using the **system locale**, so on a US machine
`date "2026-07-05"` silently evaluates to **October 7, 12173** — no error, just a
garbage date written to the contact. Build the date from numeric components instead
(this is what `save-contact --birthday` now does):

```applescript
set bday to current date
set day of bday to 1          -- avoids month-overflow, e.g. Jan 31 -> Feb
set year of bday to 2026
set month of bday to 7
set day of bday to 5
set time of bday to 0
```

### Birthdays with no known year

Apple's sentinel year is **1604**. Passing `--birthday MM-DD` uses it, and Contacts
exports the result as `BDAY;X-APPLE-OMIT-YEAR=1604:1604-07-05`, displaying as a
year-less birthday. 1604 is a leap year, so `02-29` parses correctly.

Note that Contacts normalises stored birthdays to **12:00 PM**, not midnight; this is
Contacts' own behaviour (it avoids the date shifting across timezones), not a bug.

### Addresses

`--address` accepts a comma-separated value and fills fields by part count:
`"Seattle"` → city; `"Seattle, WA"` → city + state; `"1408 E Union St, Seattle, WA"` →
street + city + state; add a fourth part for the zip. Prefix with `label=` to override
the default `home` label.

⚠️ **`--address` is additive, and idempotent only per-city.** The guard is
`if not (exists (first address whose city is "X"))`, so a *different* city is appended as a
second address rather than replacing the old one, and an existing entry for the *same* city is
skipped entirely (leaving a missing `state` unfilled). When someone **moves**, delete the stale
address explicitly — otherwise they end up filed in two cities and the wrong one may be read
back first. Measured Aug 11 2026 on two contacts in one sitting.

```bash
osascript -e 'tell application "Contacts" to delete (first address of (first person whose id is "…") whose city is "Denver")' \
          -e 'tell application "Contacts" to save'
```

Always read the result back — `get (city of addresses of P) & (state of addresses of P)`
returns *all* addresses, so duplicates are immediately visible.

### Performance trap: never iterate people in AppleScript

`repeat with p in people` over a large address book takes **minutes** (it was still running
after 90s and had to be killed). Two safe patterns:

1. **Reads/matching** → use the fast Swift binary `<repo-root>/scripts/lookup-contacts`
   (~1s, uses `CNContactStore` which is fine for reading).
   **Name lookups need `--reverse`** (`lookup-contacts --reverse "Jane"`); a name passed without
   it exits 2 with a usage error. `lookup-contacts --help` prints every mode. Family are often
   saved under a role ("Dad", "Mum"), so search by a known phone number first.
2. **AppleScript lookups** → only use native `whose` clauses, which Contacts.app evaluates
   internally: `people whose name is "Jane Doe"` returns in ~2s.

`save-contact` uses exactly this hybrid: `lookup-contacts` resolves a phone number to a
name, then a `whose` query resolves that name to a person id.

## Verification

**For AppleScript:**
```bash
osascript -e 'tell application "Messages" to get name of every chat' 2>&1 | head -5
```
Should return chat names (or "missing value" for unnamed chats).

**For Beeper CLI:**
`beeper-desktop-cli chats search --query "test" --max-items 1 --format json`

**For Full Disk Access:**
```bash
ls ~/Library/Messages/chat.db
```
Should show the file without "Operation not permitted".

## Example

**Scenario:** Extract action items from recent messages

**Using AppleScript:**
```bash
# Get recent messages - note: AppleScript Messages API is limited
osascript -e '
tell application "Messages"
    set output to ""
    repeat with c in (every chat)
        try
            set msgs to messages of c
            repeat with m in msgs
                set output to output & (text of m) & "\n"
            end repeat
        end try
    end repeat
    return output
end tell
'
```

**Using Beeper CLI (preferred for rich data):**
```bash
beeper-desktop-cli messages search --query "lunch" --sender others --max-items 20 --format json
```

## Notes

- **AppleScript limitations:** The Messages AppleScript API doesn't expose all message metadata
  (timestamps, read receipts, etc.). For rich data, use beeper-desktop-cli or direct database access.

- **Permission differences:**
  - Full Disk Access: Grants access to all protected files (broad)
  - Automation permissions: Per-app control over specific apps (granular)

- **Contacts app must be running** for AppleScript to work (it will launch automatically).

- **Message history:** AppleScript only accesses messages cached in the Messages app. Very old
  messages may not be accessible without direct database access.

- **Privacy consideration:** Beeper Desktop API only accesses messages synced to Beeper Desktop, which
  may be a subset of all your messages depending on your configuration.

## References

- [Apple Developer: Messages Scripting](https://developer.apple.com/library/archive/documentation/AppleScript/Conceptual/AppleScriptLangGuide/)
- [macOS Privacy Preferences Policy Control](https://support.apple.com/guide/security/privacy-preferences-policy-control-sec830c83560/web)
- [Beeper Developer Docs](https://developers.beeper.com/desktop-api)
