# Apple companion verification / Проверки

## Previous preview baseline

Environment: Debian GNU/Linux 13, x86_64.
Official Swift 6.4.4 (swift-6.4.4-RELEASE) toolchain obtained from Swift.org's
Debian 13 tarball; GPG signature verified against official Swift 6.x release
public-key fingerprint 52BB 7E3D E28A 71BE 22EC 05FF EF80 A866 B47A 981F.
No system installation, no account, no paid service. Toolchain files and
build cache are not included in this candidate.

Executed on Linux:

    swift test --package-path apple --scratch-path <isolated-build-directory>

Final result: **7 XCTest methods, 7 passed, 0 failures, 0 skipped**.
These are real Foundation-only tests, not an Apple app build.

| XCTest | Verified behavior |
| --- | --- |
| testProjectsSearchAndExactScope | Create separate projects, case-insensitive search, RU terms, duplicate names, reject cross-project note/context IDs |
| testUpdateVersionAndLimits | Note update/version, stale edit rejection, wrong project, oversized input |
| testPersistenceAndCorruptStoreNotReplacedByLoad | Empty first start, save/load round trip, reject corrupt JSON without replacing it |
| testContextBoundedAndNoAbsolutePath | 2,000-character excerpt, version/metadata, reject path-like source names |
| testTextAndBinaryImport | UTF-8/BOM text, metadata-only video fixture, refuse directory and invalid UTF-8 |
| testImportLimitsAndNoSymlinkTraversal | Oversize character/byte rejection, refuse symlink |
| testVoiceTextOnlyAllowlist | RU/EN known commands, reject arbitrary commands/URLs/shell strings |

Also executed:

    swiftc -frontend -parse apple/App/KostcoreApp.swift apple/App/WorkspaceModel.swift apple/Sources/KostcoreCore/*.swift

Syntax-only parse succeeded. No SwiftUI SDK/typecheck/link/run on Linux.
Foundation PropertyListSerialization parsed the project as an OpenStep plist
(29 objects) and returned a valid root object. Static checks parsed the
shared scheme XML, macOS entitlements, all source file paths and GitHub
workflow structure/permissions/pinned runner/signing settings.
These static checks do not replace Xcode's project loading/building.

## Required Apple-platform checks (not executed yet)

The prepared public macos-26 runner workflow must first pass:
1. Swift core XCTest run in macOS Xcode toolchain.
2. Native iOS Simulator compile (generic iOS Simulator, iPhone/iPad target).
3. Native macOS app compile.
4. Any SDK, deployment target, entitlement or concurrency compile diagnostics
   fixed without widening permissions.

Then run an unsigned simulator and an appropriately signed test build on Mac
using only fictional fixture data. Verify UI behavior separately:

| Scenario | Expected |
| --- | --- |
| First launch, both iPhone and iPad and Mac | Empty state, New project reachable, no requests for mic/camera/Bluetooth/local network |
| iPhone compact navigation, rotation, iPad split, Mac resizing | Projects → notes → detail reachable; no inaccessible controls; keyboard/dynamic type usable |
| Create two projects, notes and search | Current project scope only; persistence after restart; no accidental save on navigation |
| Editor | Save explicitly; stale multiwindow edits rejected or explained; unsaved drafts clearly marked |
| Import picker, cancel, text, metadata, oversize, unknown/corrupt encoding | Exact preview and destination project, no save on cancel/error, binary metadata only |
| Context preview and export, cancel | Limited excerpt/version visible; no automatic sending; correct output to chosen destination only |
| Text command UI | RU/EN supported actions require preview/Run; unsupported command does nothing; no app mic permission |
| Disabled/corrupt store | Shows error, no writing over the original file |
| macOS signed sandbox | User-selected read/write picker works, no blanket filesystem/network permission |
| Local mode with networking unavailable | Synthetic local notes/search/import/export work; cloud file-provider behavior is outside the app |
| Wearables/PC | No pair, request, port or control attempted |

Do not report these checks as passed before actual Apple-platform evidence.
No signed IPA, distribution release, provisioning, notarization or real
Meta Device Access Toolkit integration is included.

## Кратко по-русски

7 из 7 unit-тестов Foundation-only ядра реально прошли на Linux (Swift 6.4.4).
SwiftUI исходники проверены только синтаксическим парсером; структура Xcode
project/scheme/entitlements и CI проверена статически. Нативная компиляция
iOS Simulator/macOS, реальные экраны, системный выбор файлов, подписанный
sandbox и запуск на устройстве ещё не подтверждены. CI подготовлен, не
запускался. Ручной список проверок выше обязателен перед выпуском.

## Desktop context interop regression (new patch)

Base Apple branch revision f54a619184c76cf4532d6e86d4e5ef4caaa54bc9 passed
native CI (macOS-26, Xcode 26.6, 7 tests, unsigned iOS simulator/macOS builds)
before this patch. New portable suite: **11/11 XCTest passed** with Swift
6.4.4 Debian 13. Four new tests:

| Test | Boundary |
| --- | --- |
| testDesktopContextPreviewAndExplicitLocalCopy | Synthetic matching DTO; preview does not write; selected local project, independent UUID/version, no merge; persisted original metadata, stale label, local edit only |
| testDesktopContextNotesAndRejectedMalformedEnvelope | Optional document references for non-document records, malformed/wrong schema, invalid scalar types/version/project, missing/oversized text, 17 refs, invalid path/URL, 1 MiB size cap |
| testDesktopContextPickerAndNoImplicitJSONConversion | Explicit JSON mode only; regular one selected JSON; generic picker still metadata-only; malformed file/directory/symlink denied |
| testDesktopContextMetadataInvariantAndLegacyStore | Origin must match import kind; old source metadata without new optional field remains readable |

Remaining gates for this new patch: same existing Apple CI workflow must pass
again; iPhone/iPad and Mac manual picker with a synthetic exported JSON,
inspect all references, cancel then reopen (nothing added), import to chosen
project despite a same-name desktop slug, check independent UUID/version and
no network request; malformed/oversize JSON must show a failure with no new
note. Verify the import button is reachable in compact mode and that note
detail/context keep the stale provenance warning. Real Apple UI/signed
sandbox has not been exercised for this patch.

## P0 · Provenance and source versions / Источники и версии

On Linux x86_64 with Swift 6.0.3, run the following from the Apple branch root.

    swift test --package-path apple --scratch-path <isolated-build-directory>
    swiftc -frontend -parse apple/App/*.swift apple/Sources/KostcoreCore/*.swift

17 XCTest methods passed. Two regression methods first exposed 27 failed
assertions against 262c6a22. Coverage includes missing, null, duplicate and
inconsistent source fields, note compatibility, all source statuses, a second
revision with unchanged record ID and body, reordered and repeated sources,
project isolation and reading previously stored metadata. SwiftUI parsing
checks syntax only. Xcode, simulator and physical-device verification remain open.

For manual acceptance export a selected text document before and after adding
a trailing newline. Verify the same record and different source versions appear
as different snapshots in preview, list and details. Reopen the project and
confirm both copies remain. A source-less document must fail without mutation.
An ordinary note without source fields must open. Confirm no URL is activated.

На Linux прошли 17 тестов Swift. Два из них сначала выявили 27 проваленных
проверок в исходной версии 262c6a22. Вручную проверьте два экспорта одного
текста до и после добавления перевода строки. В карточках должны различаться
версии источника, после перезапуска сохраняются обе копии. Документ без
источников отклоняется, обычная заметка импортируется. Ссылки неактивны.
Проверен синтаксис SwiftUI. Сборка Xcode, симулятор и устройства не проверялись.
