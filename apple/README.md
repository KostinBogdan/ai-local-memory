# IKNOW KOSTCORE — Apple companion (development candidate)

[Русский](README.ru.md)

**Source-only candidate.** A native SwiftUI app target for iOS 17+ (iPhone and iPad)
and macOS 14+, with a Foundation-only Swift package shared by the app and XCTest.
No Mac/Xcode was available in the authoring environment. The portable core was
compiled and tested with signed Swift 6.4.4 on Debian 13; SwiftUI source was
syntax-parsed, but genuine Apple SDK builds and visual/manual device testing are
still required. The included GitHub Actions workflow is prepared, not executed.
Do not label this an installable iOS or macOS release.

## Practical first slice

- Create named local projects; add/edit versioned notes (no desktop core required).
- Search only the active project, by text, title or filename.
- Select an individual document with the system picker. Review filename, size,
  text or metadata and the exact destination project. Confirm "Add locally".
- UTF-8 TXT, MD, MARKDOWN and CSV become a local text snapshot. Limits: 1 MiB
  source text, 16,000 characters and 64 KiB UTF-8 per note. Larger/invalid files
  are refused rather than silently truncated. All other selected regular files
  (PDF/photo/video/audio etc.) add **metadata only**; original file bytes are
  not copied, extracted, uploaded or available for later attachment. Folders
  and symbolic links are rejected; there is no recursive/background scan.
- Select a note; preview a local context with project, note ID/version,
  source metadata and an explicitly marked excerpt up to 2,000 characters.
  Choose Export text and a destination in the system panel to write it.
  No automatic transfer to a model or another chat.
- Text command allowlist ("find <query>", "new note", "context", "projects",
  Russian equivalents). A supported action must be previewed and explicitly
  confirmed. No microphone capture, speech recognition or shell. The user can
  optionally dictate into the standard system keyboard; OS dictation policy
  is outside the app's control.
- NavigationSplitView provides a compact navigation flow on iPhone and
  sidebar/list/editor layout on iPad and Mac. Real compact/rotation/window
  behavior must still be inspected on Apple platforms.

An app-managed JSON snapshot in Application Support persists data on restart
(maximum 100 projects, 1,000 notes, 20 MiB encoded store). The writer validates
and atomically replaces the file; unreadable/corrupt state stops the app from
saving over it. Explicit Save stores a note. Unsaved drafts are not autosaved
when leaving a note. Local edits do not modify an imported original; source
metadata identifies the snapshot, not an always-live file link.

## Build and verification

No dependencies besides the language SDKs / SwiftUI / Foundation supplied
with Xcode. Swift package contains only portable logic and tests.

On macOS with Xcode 26.6:

    swift test --package-path apple
    open apple/KostcoreApple.xcodeproj

Choose the KostcoreApple scheme, a native iPhone/iPad simulator or "My Mac".
This is a multiplatform native target, not Mac Catalyst. For CI-equivalent
compile-only builds without credentials:

    xcodebuild -project apple/KostcoreApple.xcodeproj -scheme KostcoreApple \
      -configuration Debug -sdk iphonesimulator -destination 'generic/platform=iOS Simulator' \
      CODE_SIGNING_ALLOWED=NO CODE_SIGNING_REQUIRED=NO build

    xcodebuild -project apple/KostcoreApple.xcodeproj -scheme KostcoreApple \
      -configuration Debug -sdk macosx -destination 'generic/platform=macOS' \
      CODE_SIGNING_ALLOWED=NO CODE_SIGNING_REQUIRED=NO build

The repository workflow, .github/workflows/apple-companion.yml, uses
standard public macos-26, Xcode 26.6 at the known image path, a version-pinned
checkout action, read-only permissions, no secrets, and a 20-minute limit.
It skips private repositories so it does not consume their billable/included
minutes. Published runner image labels are not immutable; if that Xcode
version disappears, verify the official image before updating the path.
No paid runner, package manager or developer account is required for these
compile-only public CI steps. No signing, notarization, TestFlight, provisioning
profile, App Store submission or signed IPA is produced. Before installing
on a physical device the user must configure appropriate Apple signing and
provisioning personally in their own account. The prototype bundle identifier
is a placeholder, not a reserved App Store identity.

Portable core on Linux: an official Swift toolchain for the installed
distribution is sufficient, for example signed Swift 6.4.4 from Swift.org.
Run "swift test --package-path apple"; this does not build SwiftUI or simulate
an Apple device. See [TESTS.md](TESTS.md) for what was actually checked and
the manual Apple acceptance gate.

## Data boundary

No network service, remote authentication, WebView, analytics library, cloud
connector, desktop SQLite/MCP binding, background recording or arbitrary system
control. All notes and metadata stay in the app-managed local store; import
opens only a user-selected file with temporary security scope and no retained
bookmark or absolute source path. OS file providers can themselves retrieve a
user-selected cloud file, and OS-level backup/sync may include app files or
a user-chosen export destination. The app does not promise to exclude those
OS services, nor does it actively upload or synchronize data.
The current store is plaintext and intended for one app process; it is not
a secure multi-process database, remote project permission system or substitute
for OS access controls. Context may still contain sensitive text chosen by the
user; always preview it before sharing elsewhere.

The macOS target declares sandbox and user-selected read/write entitlement
for system picker import/export; actual signed sandbox behavior is a manual
test gate. The iOS app has no microphone, camera, Bluetooth, or background
recording entitlement/request. Unsigned CI compile alone is not proof of
runtime sandbox enforcement. No live PC, remote port or external account is
accessed.

## Meta wearables — future capability-gated adapter ONLY

Official [Meta Wearables Device Access Toolkit for iOS](https://github.com/meta/meta-wearables-dat-ios)
is a Swift Package in developer preview. Do not fetch or link its SDK in this
candidate. The current capability is **unavailable**. No permission request,
device pairing, registration, data collection or developer agreement acceptance.

Before a future iOS-only adapter: verify exact supported glasses model/OS,
SDK version and distribution terms; opt in through an owner-authorized pairing
and app configuration; check each capability independently (photo, video,
audio, display where supported) and require the applicable OS/device
permissions. Explicit start/stop, preview, scoped project destination and
visible privacy state are mandatory. The default must be off. Unavailable
capabilities must return an explicit unsupported state. Do not assume headset,
Mac, iPad, Display, or Android support from iOS SDK marketing; validate each
on real supported hardware. The official SDK docs describe an analytics opt-out;
review configuration and privacy terms before integrating. An SDK capable of
streaming does not authorize recording other people or background capture.
No local PC ports or blanket file access for glasses. This architecture is
future work, not an implemented adapter.

## Sources reviewed for build/forward plan

- [GitHub runner image (macOS 26, arm64)](https://github.com/actions/runner-images/blob/main/images/macos/macos-26-arm64-Readme.md)
- [GitHub standard runner reference](https://docs.github.com/en/actions/reference/runners/github-hosted-runners)
- [Swift official Debian 13 toolchain](https://www.swift.org/install/linux/debian/13/)
- [Swift release signing keys](https://www.swift.org/keys/active/)
- [Meta official DAT iOS repository](https://github.com/meta/meta-wearables-dat-ios)
