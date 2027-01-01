# IKNOW KOSTCORE – local folder synchronization (P0 candidate)

This **unreleased** first slice adds incremental indexing of an explicitly selected
local directory to the open-source AI Local Memory core. It is not a GUI, continuous
watcher, cloud connector, or approval to send an entire directory to a model.

## Try with a synthetic folder

Run from the candidate's source directory using Python and SQLite FTS5. Install
the optional dependencies from the existing requirements file for PDF extraction.
Use a fresh private data directory (see the README's manual setup). In PowerShell:

    $fixture = Join-Path $env:TEMP ("kostcore-fixture-" + [guid]::NewGuid())
    New-Item -ItemType Directory -Path $fixture
    Set-Content -Encoding utf8 -Path (Join-Path $fixture 'note.txt') -Value 'Violet sample'
    $env:AI_MEMORY_HOME = Join-Path $env:TEMP ("kostcore-data-" + [guid]::NewGuid())
    python memory_cli.py sync-folder demo fixture $fixture --confirm-folder-access
    python memory_cli.py search demo violet

The operator selects a directory and confirms permission. This will index all
supported visible regular files under it into the named project. Do not select
folders containing credentials, private data not approved for that project,
or another workspace's data. The existing per-project MCP permission controls
remain in force: if a project has already been enabled for a model, retrieved
content may be sent to that model provider. A heuristic secret filter is only a
safeguard; it cannot detect every secret. The SQLite database and backups remain
plaintext.

A successful sync returns the counts indexed, unchanged, removed, unavailable and
errors. Re-run the same command after changing a file. The folder label references
the same absolute directory and filesystem identity across runs; it cannot be
silently rebound to another directory (choose a different label only when approved).
The data directory and chosen source may not overlap.

On macOS, OS aliases such as `/var/folders` and `/tmp` can have a symlink
ancestor. Before selecting or approving a folder, the operator can enter that
directory in a terminal and use `pwd -P` to display its physical absolute path
(for example, under `/private/var` or `/private/tmp`). Review and explicitly
select that physical directory in the GUI or CLI. The core deliberately rejects
redirected paths and does not resolve or follow untrusted links automatically.

- Supported extensions: TXT, Markdown, CSV, DOCX and PDF (optional pypdf).
  Existing extraction limits remain: 10 MiB input, 200,000 extracted characters,
  PDF at most 200 pages, no encryption; no OCR.
- Each scan hashes every eligible file (including unchanged ones) with SHA-256;
  only changed/new content is parsed, chunked, embedded and indexed. This avoids
  relying on mtimes alone. No multi-terabyte performance claim is made.
- The actual folder is not copied into the private store. The index retains the
  approved chunks, source mapping, file fingerprint, source version and status.
- Search results include bounded project-scoped source references: label,
  relative path, chunk, source version, and status. Original absolute folder paths
  are stored only in local SQLite metadata, never included in the MCP result.
  The source key is a logical identifier, not a clickable URL. Use the existing
  memory_read ID/version workflow to retrieve a matching chunk.
- A complete scan of the same directory archives missing sources; it never
  deletes original files. Deduplicated text stays searchable while another source
  still links to it. Old SQLite revisions and backups are not physically erased.
- An absent/replaced root returns offline and retains the prior snapshot. A
  replacement detected before commit rolls back in-progress index changes, retaining
  the earlier snapshot as unavailable.
  An incomplete scan avoids all automatic removals; affected old references are
  marked unavailable. An extraction error retains the last supported snapshot
  marked error rather than claiming current file contents. A source may be
  searchable when offline/error; inspect its status before treating it as current.
- Dotfiles and entries with the Windows hidden attribute, symlinks, Windows
  reparse points, cross-device descendants,
  hardlinks and non-regular files are not followed. Stable directory identity
  and before/after file metadata checks guard ordinary changes; this is NOT a
  security sandbox against an adversary concurrently manipulating directories.
  Explicit approval and OS access control are still required. The legacy manual
  index command shares the regular-file, link and identity checks.
- Local index and manifest changes are in one SQLite write transaction to avoid
  overlapping sync/index operations. Run one sync at a time; large folders can
  block other writes while extraction/optional local embeddings finish.

The source_version counts successfully indexed file snapshots within the selected
folder. It is distinct from the existing record version (document chunks can
receive new record IDs on replacement). The current candidate does not provide
historical document restoration by file-version, automatic folder rebind/removal,
per-source MCP ACLs, scheduled scans, voice, or a desktop UI.

## Verify

    python -B -m unittest discover -v
    python -B -m unittest -v integration

Candidate tested on Linux with synthetic files only (including a mocked Windows
file-attribute fixture). Windows directory identity,
reparse handling, Windows installation helper and actual local embedding model
still need platform-specific verification before announcing a new release. Existing
v0.1.0 release and its tag must remain unchanged.
