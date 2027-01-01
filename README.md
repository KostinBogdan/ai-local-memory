# IKNOW KOSTCORE

English | [Русский](README.ru.md) | [Roadmap](ROADMAP.md) | [Дорожная карта](ROADMAP.ru.md)

**Memory at the core.** A local-first knowledge platform for people and AI agents.

[AI Local Memory](#pick-up-where-you-left-off) is the existing open-source memory core. The IKNOW KOSTCORE platform builds on it: your own storage, selective context retrieval, and a single place to manage approved data sources across compatible AI clients.

> **Project status:** The v0.1.0 memory core is implemented and tested as described below. The v0.3.2 interface is a standalone interactive design prototype using fictional data; it is not connected to the core, local files, cloud accounts or AI models. Future integrations are in the [development roadmap](ROADMAP.md).

[Open the interactive design prototype file](IKNOW-KOSTCORE-v0.3.2-UX-Demo.html), choose Download raw file on GitHub, and open the downloaded HTML locally in a browser to explore the two-panel interface. The demo makes no external network requests. It includes a chat composer, file/audio/video attachment examples, destination and context preview, and simulated Windows/Linux system settings with backup and rollback. 25 logic checks passed; the corrected desktop chat and settings layouts were visually checked in Chrome on Windows. The mobile viewport still needs visual verification. The UI is not connected to the core or OS.

AI Local Memory gives developers and project leads a place to keep project
knowledge outside any one chat. Your files stay on your computer. A local
SQLite database stores notes, session summaries, revisions and searchable
passages from documents you choose to index. Growing this collection uses
local disk space and does not require a larger cloud storage plan.

When you switch assistants or start a new chat, a client using the Model
Context Protocol (MCP) can search a project you have enabled. It can then
request a matching note or passage by ID. This lets you work with a collection
larger than a single conversation without sending the whole collection to
the model.

**Limits in v0.1.0.** The client must request saved information. Retrieval
does not guarantee recall or extend the model's context window. Token limits,
client restrictions and file indexing limits still apply. The server does
not automatically import cloud chat history. The database and backups are
unencrypted. A connected client may send retrieved text to its model provider.

**По-русски.** AI Local Memory хранит знания о проекте на вашем компьютере,
отдельно от чатов. Коллекцию можно пополнять без увеличения облачной квоты.
Чтобы продолжить работу в новом чате, помощник через MCP может запросить
нужную заметку или фрагмент документа из разрешённого проекта. Загружать
всю коллекцию в чат не нужно. Лимиты модели и клиента сохраняются.

## Pick up where you left off

After the setup below, try this example with the fictional `demo` project.

1. In one chat, ask your assistant to save a design decision using `memory_save`.

   ```json
   {"project":"demo","kind":"project","title":"Buttons","body":"Use violet for primary buttons. Check contrast on white next."}
   ```

2. In a new chat, connect an MCP client to the same data directory and ask,
   “What did we decide about buttons in `demo`, and what should I check next?”
   The assistant can call `project_context` with `{"project":"demo","query":"buttons"}`.
3. The recent notes include the violet button decision and the contrast check.
   To find an older note, use `memory_search` and pass its ID to `memory_read`.

## Start in PowerShell

Use Python 3.14 with SQLite FTS5. Run from this directory. The core needs no pip packages.
Choose a fresh private data directory outside the checkout. Never point this demo at an existing store.

    python -m venv .venv
    $py = (Resolve-Path .\.venv\Scripts\python.exe).Path
    $env:AI_MEMORY_HOME = Join-Path $HOME ("memory-demo-" + [guid]::NewGuid())
    $env:AI_MEMORY_HOME
    & $py memory_cli.py init
    & $py memory_cli.py allow-mcp demo --confirm-model-access
    Set-Content -Encoding utf8 -Path "$env:AI_MEMORY_HOME\Documents\seed.txt" -Value "Violet sample"
    & $py memory_cli.py index demo seed.txt
    & $py memory_cli.py search demo violet

Save the printed path for later sessions. AI_MEMORY_HOME is required and must be absolute.
To configure a stdio client, substitute the full paths printed by these commands
into its command, argument and environment fields.

    $py
    (Resolve-Path .\server.py).Path
    $env:AI_MEMORY_HOME

Example client configuration with fictional paths

    {"mcpServers":{"notes":{"command":"D:/example/code/.venv/Scripts/python.exe",
      "args":["D:/example/code/server.py"],"env":{"AI_MEMORY_HOME":"D:/example/data"}}}}

The server reads newline-delimited JSON-RPC on stdin. The client sends
[initialize](https://modelcontextprotocol.io/specification/2025-11-25/basic/lifecycle)
with protocolVersion, a capabilities object and clientInfo containing name and version.
After a successful response it sends notifications/initialized. Invalid required
initialization fields and unknown [tools](https://modelcontextprotocol.io/specification/2025-11-25/server/tools)
return JSON-RPC error -32602. A denied project operation on a known tool returns
a tool result with isError set to true. If the local settings file is malformed,
startup fails with a generic message on stderr. Check AI_MEMORY_HOME, JSON syntax,
project lists and storage permissions locally.

Use the example above after initialization. Supply `expected_version` to
`memory_update`. Use `session_summary` to save a recap and `memory_status`
to check record counts for a project.

## Operator controls

    & $py memory_cli.py backup
    & $py memory_cli.py unindex demo seed.txt
    & $py memory_cli.py deny-mcp demo
    & $py memory_cli.py --help

Backup copies the entire database to Backups, excluding settings and source files.
The local CLI has full access. MCP defaults to no projects. An allowed client can
read and modify notes and read indexed text. Client or model providers may receive it.
Use separate data roots for separate trust boundaries. Treat stored text as untrusted.
Only grant --allow-archive with allow-mcp if needed. memory_delete requires confirmed=true,
a client assertion, and only archives. Revisions and backups persist in plaintext.
Avoid secrets even with the heuristic filter. Protect the entire directory with OS permissions.

Config/settings.json is created by allow-mcp. The CLI manages mcp_allowed_projects and
mcp_archive_projects as lists of lowercase slugs. Edit only with writers stopped.
Optional embedding_model defaults to empty (off). Setting it sends text and queries to
embedding_backend ollama (loopback port 11434) or llama_local (11437).
Restart the server and run memory_cli.py reembed demo after changing models.
Without vectors search falls back to FTS. Use trusted documents only.
TXT, CSV and Markdown use UTF-8. DOCX uses standard library XML.
For optional PDF extraction run '& $py -m pip install -r requirements.txt' in PowerShell.
The optional pypdf pin is BSD-3-Clause. No dependency is bundled.

## Verification

Run from the source folder. Tests use temporary stores and synthetic data.
The standard library suite needs no extra packages.

    & $py -B -m unittest discover -v

For the integration suite, use a disposable development venv. These direct
versions reproduce the reviewed combination. Transitive dependencies are not locked.

    & $py -m pip install -r requirements-test.txt "mcp==1.30.0" "python-docx==1.2.0" "pypdf==6.21.4"
    & $py -m pip check
    & $py -B -m unittest -v integration

Manual setup was verified on Windows x64 with Python 3.14.5 and SQLite 3.50.4 with FTS5.
All 11 core tests and 3 integration tests passed. pip check found no broken
requirements. Integration covers two Python MCP SDK sessions over stdio,
DOCX and PDF extraction. A separate manual check across three server launches
verified project isolation and live access revocation with MCP 2025-11-25.

| Direct package | Tested version | Use | Package license |
| --- | --- | --- | --- |
| mcp | 1.30.0 | Integration client only | MIT |
| python-docx | 1.2.0 | Integration fixture only | MIT |
| pypdf | 6.21.4 | Optional PDF import and integration tests | BSD-3-Clause |

These licenses apply to the dependencies. Review provenance and notices before
distribution. The ignore file uses an allowlist. Add new public filenames deliberately.

Real embedding models remain untested. The vector test uses a stub.
No other platform, specific desktop client or full protocol conformance is claimed.

## Optional Windows helpers (review before running)

Only the syntax of the three helper scripts was checked. Windows execution policy
blocked the installer on the review machine. Neither registration script was run.
Use the manual Python setup above if scripts are restricted.

From the source folder run .\Install.ps1 -Destination D:\example\code to create a
new runtime directory and venv. Change into that directory and skip the venv creation
step above. Run tests from source. CLI --home ABSOLUTE_PATH before a subcommand
overrides AI_MEMORY_HOME. CLI output can contain private text and file paths.
Neither SQLite nor backups use application-level encryption.

Only after configuring AI_MEMORY_HOME, optionally run .\Register-Codex.ps1 or
.\Register-Backup.ps1 -At 19:00. These change the Codex registry or create a daily
interactive Windows task for the current user. They capture the selected path.
Neither runs during setup. Scheduled backups accumulate until manually removed.
Registration is untested. Check for existing registrations before use.

## Android prototype / Android-прототип

This branch is the native local-only Android 0.1.0-alpha companion. See [Android README (RU/EN)](android/README.md) and [test scope](android/TESTING.md). The debug APK is built using the standard GitHub-hosted runner and preinstalled Android SDK; successful compilation and actual device validation are separate. The wearable adapters are a simulator/interface only; no real Meta or Android XR connection, network or background capture.

В этой ветке находится нативный локальный Android-компаньон 0.1.0-alpha. [Описание RU/EN](android/README.md), [проверки](android/TESTING.md). Debug APK собирается на стандартном runner GitHub с предустановленным SDK. Сборка и проверка на реальном устройстве — отдельные этапы. Подключение очков пока симулируется; нет реальной интеграции Meta/XR, сетевой передачи или фоновой записи.

## Current work / Текущая работа

**English:** The [P0 preview](https://github.com/KostinBogdan/ai-local-memory/tree/p0-preview) development branch adds explicitly authorized local folder indexing with SHA-256, incremental extraction, logical source references and freshness status, and MCP hardening. Linux: 41 discovered and 3 integration tests passed. Windows: 40 discovered and 3 integration tests passed, one Unix FIFO test skipped; a real Hidden attribute check also passed. The v0.1.0 tag remains unchanged. This branch is not a production release: GUI integration, automatic sync, external accounts, per-agent ACL and actual OS settings are unfinished.

**Русский:** В [ветке P0 preview](https://github.com/KostinBogdan/ai-local-memory/tree/p0-preview) реализованы индексация явно выбранной папки, SHA-256 и обработка только изменившегося содержимого, логические ссылки на источники, статус доступности и исправления MCP. Linux: 41 автоматический и 3 интеграционных теста прошли. Windows: 40 автоматических и 3 интеграционных прошли, один Unix-специфичный FIFO-тест пропущен; отдельно проверен реальный атрибут Hidden. Тег v0.1.0 не изменён. Это кандидат разработки, не готовый релиз: интеграция GUI, автоматическая синхронизация, внешние аккаунты, индивидуальные права агентов и реальные системные настройки пока не завершены.

## Development direction

The platform is designed around one practical workflow: ask a question, obtain a reference to the original source and its relevant passage, and continue the work in a compatible model. Planned capabilities include local indexing and incremental synchronization, opt-in cloud connectors, local offline model support, a two-panel desktop launcher, voice input, an audited agent access layer and optional PC automation. Features are not claimed as implemented until verified.

See [ROADMAP.md](ROADMAP.md) for milestones, boundaries and acceptance tests.

## Development team

- **[Bogdan Kostin (Iknow)](https://github.com/KostinBogdan)** — project creator, owner and maintainer.
- **Gogi** — AI development collaborator, supporting architecture, implementation, testing, documentation and coordination of AI agents under the maintainer's direction.

Gogi is an OpenAI-powered assistant, not a human maintainer. This is an independently developed project, not an official OpenAI product or endorsement.

## License

[MIT License](LICENSE). Copyright (c) 2027 Bogdan Kostin.
