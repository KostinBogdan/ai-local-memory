# IKNOW KOSTCORE: development roadmap

English | [Русский](ROADMAP.ru.md)

The goal is an independently owned, local-first knowledge workspace. It does not increase a model's context window or remove provider limits. A compatible agent retrieves selected evidence from an authorized collection instead of uploading the entire archive.

## Current release

- AI Local Memory v0.1.0: SQLite, FTS5, versioned notes, session summaries, controlled MCP retrieval, CLI indexing and backups.
- See README for the verified test scope and limitations.
- v0.3.2 design demo: simulated two-panel launcher, sources, agent permissions and synchronization workflows. No actual integrations. Download the HTML and open it locally.
- The repository URL and v0.1.0 tag remain unchanged.

## P0: usable local workspace

The [p0-preview branch](https://github.com/KostinBogdan/ai-local-memory/tree/p0-preview) contains the initial local folder-sync and MCP hardening slice. Unit and integration tests passed on synthetic Linux/Windows fixtures (see README for exact counts and one platform skip). A working local PySide6 launcher and local launch-scoped MCP profiles are now implemented in preview; packaged distribution and remaining P0 milestones are planned.

- Desktop launcher (Python/PySide6), two-panel source and document navigation, project selection, source status, explicit indexing and local-only search.
- Onboarding: select an approved directory, index supported files, connect a compatible MCP client.
- Incremental indexing with file fingerprints and clear queued/indexed/error/offline states. Avoid re-indexing unchanged content. Distinguish deletion from a temporarily unavailable source.
- Link-first retrieval: source reference, relevant excerpt, document version and project identity. Provide a bounded context bundle and manual export when automatic integration is not supported.
- Project/source permissions and revocation, with recorded access decisions. Separate private stores and avoid indexing secrets. Preserve existing core defaults.
- Chat composer with explicit attachment selection (document, image, audio, video, file), destination capability checks, preview, removal and confirmation. Adding an attachment, authorizing its indexing, and sending selected content to a model are separate actions. No real media transmission in the mockup.
- Backup and restore of versioned data; provide clear warnings for plaintext stores.

Acceptance: with synthetic test files, find the right document and excerpt, update a changed document, deny a disallowed project, revoke access, and search with networking disabled. Measure performance rather than promising unlimited storage or context.

## P1: synchronization and assistants

- Optional local model integration via a user-configured runtime; keyword-search fallback without a model. Local agents work offline only when models and data are installed locally.
- Opt-in cloud connectors using official APIs and account authorization. Select sources and folders independently; per-account schedule, manual sync, conflict handling and transparent errors. No blanket access.
- Compatible hosted chat integration using explicitly authorized MCP transport (including secure tunnels where the client/workspace supports them). Hosted models need a network connection. Do not promise universal compatibility or automatic chat-history import.
- Optional system tray, user-controlled startup, voice input and synchronization timer.
- OCR and additional formats, with measured extraction quality.

Acceptance: demonstrate local and authorized cloud indexing with synthetic data, per-source synchronization, source references, offline fallback, and revocation. Test each supported client independently.

## P2: controlled agent workspace

- Separate, opt-in PC-control module with scoped capabilities, visible activity, audit and confirmation for consequential operations.
- Supported Windows/Linux settings catalog with current and proposed values, typed change preview, minimal permissions, explicit confirmation/elevation, backup, rollback and audit. No arbitrary commands or weakening security protections.
- Local task runners and authenticated mobile/device access. Android and Apple companion previews now support explicit one-record desktop context snapshot import with review and local destination selection (no privileges transferred). Secured automatic synchronization and authenticated remote access remain future work. No open unauthenticated control ports.
- Wearables through capability-gated official Meta Wearables Device Access Toolkit and Android XR APIs: phone companion for paired glasses, display layout where supported, explicit voice/camera sessions and review before any data is sent. No arbitrary APK on ordinary Ray-Ban Meta, no hidden capture. SDK and hardware validation remain required.
- One-click secure project invitation with HTTPS, explicit scope, read-only default, authenticated recipient, expiry, revocation and audit; optional custom hostname. No exposure of the entire computer or storage. Hosting, domain purchase, DNS configuration and actual sharing are separate authorized actions.
- Explicit user control over storage location, retention, access, and export.

Acceptance: prove scope enforcement and denied commands, then test only approved workflows with fictional data.

## Non-goals

No automatic collection of private data, hidden screen or microphone recording, credential capture, blanket file permissions, unlimited model memory or universal provider access. Do not silently send private documents to a third party. Never present planned features or mockups as completed integrations.

## Contributing

Issues and contributions are welcome. Use synthetic fixtures, document reproducible steps, respect the MIT license and never include private databases, tokens, credentials or customer documents.
