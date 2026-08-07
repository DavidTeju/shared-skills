---
name: macos-etc-hosts-blocking
description: |
  Correctly block domains via /etc/hosts on macOS, avoiding the IPv6 bypass pitfall.
  Use when: (1) blocking domains in /etc/hosts but they're still accessible,
  (2) setting up scheduled domain blocking with launchd, (3) building self-enforcing
  blockers that resist manual override. Covers: IPv6 bypass fix, DNS cache flushing,
  launchd scheduling, and PPID-based execution restriction.
user-invocable: false
---

# macOS /etc/hosts Domain Blocking

## Problem

Blocking domains in `/etc/hosts` with `0.0.0.0` entries doesn't work if the domain
has an IPv6 (AAAA) DNS record. macOS will silently fall back to the IPv6 address
and connect successfully, completely bypassing the block.

## Context / Trigger Conditions

- Added `0.0.0.0 example.com` to `/etc/hosts` but the domain is still reachable
- `dscacheutil -q host -a name example.com` shows both an `ip_address: 0.0.0.0`
  AND an `ipv6_address` that isn't `::` or `::0`
- Python's `socket.getaddrinfo()` returns `AF_INET6` entries with real addresses
- Any modern API endpoint (Anthropic, OpenAI, GitHub, etc.) — most have AAAA records

## Solution

### 1. Always add both IPv4 AND IPv6 null entries

```
0.0.0.0 example.com
::0 example.com
```

**Not just `0.0.0.0`**. The `::0` entry maps the domain to the IPv6 null address,
preventing IPv6 fallback.

### 2. Flush DNS cache after every edit

```bash
dscacheutil -flushcache
killall -HUP mDNSResponder 2>/dev/null || true
```

Both commands are needed — `dscacheutil` clears the user-space cache,
`mDNSResponder` handles system-level resolution.

### 3. Existing connections survive hosts changes

Modifying `/etc/hosts` only affects **new** DNS lookups. Already-open TCP connections
(e.g., a running Claude Code session) will continue working until they disconnect.
The block takes effect when a new process tries to connect.

### 4. Scheduled blocking with launchd

Use two LaunchDaemons (not LaunchAgents — you need root for `/etc/hosts`):

- One plist to run `block` at the desired time
- One plist to run `unblock` at the desired time
- Place in `/Library/LaunchDaemons/` with `root:wheel` ownership

### 5. Restrict manual unblocking via PPID check

To prevent the user from manually running `unblock`, check if the parent process
is launchd (PID 1):

```bash
if [ "$PPID" -ne 1 ]; then
    echo "Unblock is only available via the scheduled launchd job."
    exit 1
fi
```

This allows the scheduled job to unblock but rejects interactive terminal invocations.

## Verification

After applying blocks, verify both protocols are null:

```bash
dscacheutil -q host -a name example.com
# Should show:  ip_address: 0.0.0.0  AND  ipv6_address: ::
```

Or with Python:
```python
import socket
print(socket.getaddrinfo('example.com', 443))
# All entries should resolve to ('0.0.0.0', ...) or ('::', ...)
```

## Notes

- `/etc/hosts` does NOT support wildcards (`*.example.com` won't work). List each subdomain explicitly.
- For wildcard blocking, use DNS-level tools (NextDNS, Pi-hole, AdGuard Home).
- The hosts file approach is a stopgap — it's bypassable with sudo access to edit the file directly.
