# IKNOW KOSTCORE: development roadmap

The goal is an independently owned, local-first knowledge workspace. It does not increase a model's context window or remove provider limits. A compatible agent retrieves selected evidence from an authorized collection instead of uploading the entire archive.

## Current release

- AI Local Memory v0.1.0: SQLite, FTS5, versioned notes, session summaries, controlled MCP retrieval, CLI indexing and backups.
- See README for the verified test scope and limitations.
- v0.2 design demo: simulated two-panel launcher, sources, agent permissions and synchronization workflows. No actual integrations. Download the HTML and open it locally.
- The repository URL and v0.1.0 tag remain unchanged.

## P0: usable local workspace

- Desktop launcher (Python/PySide6), two-panel source and document navigation, project selection, source status, explicit indexing and local-only search.
- Onboarding: select an approved directory, index supported files, connect a compatible MCP client.
- Incremental indexing with file fingerprints and clear queued/indexed/error/offline states. Avoid re-indexing unchanged content. Distinguish deletion from a temporarily unavailable source.
- Link-first retrieval: source reference, relevant excerpt, document version and project identity. Provide a bounded context bundle and manual export when automatic integration is not supported.
- Project/source permissions and revocation, with recorded access decisions. Separate private stores and avoid indexing secrets. Preserve existing core defaults.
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
- Local task runners and optional mobile access with authentication and permissions; no open unauthenticated control ports.
- Explicit user control over storage location, retention, access, and export.

Acceptance: prove scope enforcement and denied commands, then test only approved workflows with fictional data.

## Non-goals

No automatic collection of private data, hidden screen or microphone recording, credential capture, blanket file permissions, unlimited model memory or universal provider access. Do not silently send private documents to a third party. Never present planned features or mockups as completed integrations.

## Contributing

Issues and contributions are welcome. Use synthetic fixtures, document reproducible steps, respect the MIT license and never include private databases, tokens, credentials or customer documents.
