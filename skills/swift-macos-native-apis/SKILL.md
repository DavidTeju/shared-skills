---
name: swift-macos-native-apis
description: Choose between compiled Swift and AppleScript for macOS integrations, especially slow batch lookups, permission differences and Contacts writes that stall with XPC error 4097.
user-invocable: false
---

# Swift for macOS integrations

For repeated lookups, compile a Swift helper once with `swiftc -O`. Batch requests in
one process and return JSON on stdout. Use `CNContactStore` for Contacts and
`EKEventStore` for calendars and reminders. Avoid iterating over entire collections
through AppleScript. Keep AppleScript for app-specific commands and one-off actions.

Check permissions from the process that will actually run the helper. A successful
interactive read doesn’t establish that a background job can write.

**Contacts writes can look like a hang.** An unsigned command-line helper may read
contacts successfully, then spend about a minute retrying a `CNSaveRequest` with
`NSCocoaErrorDomain` code `4097`. Check the XPC error before increasing the timeout.
Keep the Swift lookup and use AppleScript to write through Contacts.app. This
requires Automation permission. When names collide, use Contacts.app’s own
`id of person` to select the card. Call `save`, then read the card back to verify it.
