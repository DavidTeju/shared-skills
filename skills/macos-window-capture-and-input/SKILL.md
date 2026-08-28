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

Chrome prevents one extension from attaching `chrome.debugger` to another extension's page. If a
popup is absent from Accessibility and browser targets, use another workflow or human interaction;
coordinate clicking is not reliable.

## Red Flags

- Cropping screenshots before trying `screencapture -l`
- Selecting a window by title alone
- Assuming Retina means exactly 2x
- Assuming `AXWebArea` or web controls exist inside a Chromium extension popup
- Using System Events while promising no focus change
- Claiming PID-targeted input reaches a particular tab or popup
- Attaching CDP to another extension's protected page

Blank captures suggest missing Screen Recording permission. Ignored events suggest
Accessibility/Input Monitoring permission or wrong key-window routing. Report either explicitly.
