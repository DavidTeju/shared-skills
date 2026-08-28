---
name: macos-window-capture-and-input
description: Use when an agent must capture a macOS window without focusing its app, screenshots show the wrong Space or scale, or synthetic input must reach a background process, browser window, or extension popup.
---

# macOS Window Capture and Synthetic Input

## Overview

Capture through WindowServer IDs. Synthetic input reaches a process or key window, not an
arbitrary tab or DOM element.

## Quick Reference

| Need | Use | Critical limitation |
| --- | --- | --- |
| Capture one window | `CGWindowListCopyWindowInfo`, then `screencapture -l` | Match owner and title |
| Capture across Spaces | `.optionAll` plus window-ID capture | Do not require `kCGWindowIsOnscreen` |
| Inspect native app chrome | Accessibility (`AXUIElement`) | Chromium web content may be absent |
| Traverse a virtualized Catalyst list | System Events/JXA + direct validated hierarchy | Avoid `entire contents`; only visible rows exist |
| Send keys without changing the frontmost app | `CGEventPostToPid` | Routes to the app's key window, not a chosen tab |
| Drive a background webpage | Browser controller or CDP | Cannot attach across extension boundaries |
| Send keys with System Events | Only when focus theft is acceptable | Keystrokes go to the frontmost app |

Use `swift-macos-native-apis` for compiled helpers.

## Capture by Window ID

Enumerate with `.optionAll`, then select using owner PID/name, title, bounds, and layer. Titles are
not unique.

```swift
import CoreGraphics

let windows = CGWindowListCopyWindowInfo(
  [.optionAll, .excludeDesktopElements],
  kCGNullWindowID
) as! [[String: Any]]

for window in windows {
  let owner = window[kCGWindowOwnerName as String] as? String ?? ""
  let title = window[kCGWindowName as String] as? String ?? ""
  let id = window[kCGWindowNumber as String] as? Int ?? 0
  guard owner == "Microsoft Edge",
        title.contains("Bitwarden"),
        id != 0 else { continue }
  print(id)
}
```

```bash
screencapture -x -o -l "$window_id" /tmp/window.png
```

Window-ID capture needs neither activation nor coordinate cropping. System Events reports logical
points while captures use pixels; the ratio is not reliably 2x. If coordinates are unavoidable,
measure the actual bounds and image dimensions.

## Input and Accessibility Boundaries

`CGEventPostToPid(pid, event)` preserves the foreground application, but the target app chooses
the key window. It cannot select a Chromium window, tab, renderer, or extension popup. Use it only
when the intended key window is already known.

Accessibility exposes Chromium's window and browser chrome, not extension HTML. An
`AXButton` may be a window control; verify its hierarchy and effect before pressing it.

## Virtualized Catalyst Lists

Direct `AXUIElementCreateApplication(pid)` can expose a Catalyst app's menu bar while
`kAXWindowsAttribute` is empty. Before concluding the UI is inaccessible, check System
Events/JXA: its application bridge may expose the full window hierarchy.

Do not use `entire contents of window 1` in a paging loop. It flattened a real Catalyst
window in ~12 seconds per page. Instead:

1. Map the hierarchy once.
2. Record the shortest child-index path to a stable identifier.
3. Validate the identifier and expected role every run; fail closed if the layout changes.
4. Read only the target table and its visible row children.

Virtualized tables expose only rendered rows. Paginate with state-only Accessibility
actions such as `AXScrollDownByPage` / `AXScrollUpByPage`; screenshots cannot reveal
offscreen rows. Identify page state using stable row names/IDs, never live fields such as
distance, battery, or staleness.

Search from the current page outward. Scan the full list before resolving ambiguous names,
but preserve unknown timestamp/status text rather than treating it as current.

### Focus verification

State-only JXA Accessibility actions can preserve the foreground app; keystrokes and
unconditional menu clicks may not. Check state before mutating (for example, do not click
an already-selected tab), and launch an already-running app only when its window is absent.

Monitor foreground-app transitions continuously during the integration test. A before/after
check misses brief focus theft followed by restoration.

Chrome prevents one extension from attaching `chrome.debugger` to another extension's page. If a
popup is absent from Accessibility and browser targets, use another workflow or human interaction;
coordinate clicking is not reliable.

## Red Flags

- Cropping screenshots before trying `screencapture -l`
- Selecting a window by title alone
- Assuming Retina means exactly 2x
- Assuming `AXWebArea` or web controls exist inside a Chromium extension popup
- Using System Events keystrokes or unconditional menu clicks while promising no focus change
- Treating a screenshot as the complete contents of a virtualized list
- Comparing pages using live distance/staleness fields
- Trusting before/after focus checks without monitoring transitions
- Claiming PID-targeted input reaches a particular tab or popup
- Attaching CDP to another extension's protected page

Blank captures suggest missing Screen Recording permission. Ignored events suggest
Accessibility/Input Monitoring permission or wrong key-window routing. Report either explicitly.
