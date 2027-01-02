# IKNOW KOSTCORE – desktop P0 candidate

[Русский](DESKTOP.ru.md) | [Core README](README.md) | [Folder sync](FOLDER_SYNC.md)

**A working local GUI, not the HTML mockup.** This optional PySide6 / Qt Widgets
launcher invokes the tested SQLite/FTS5 `Store` and `sync_folder` directly
from the P0 preview branch. It does not modify the core or start an MCP server.

## Run in a separate test checkout

Python 3.12 is the tested interpreter for this GUI candidate. Install an official
Qt for Python wheel inside a dedicated virtual environment; the desktop packages
are not bundled and do not change the standard-library core requirements.
Optional PDF support uses the existing requirements file. Installation can require
network access to the package registry; the running launcher has no network
connector.

Windows PowerShell (candidate; platform-specific GUI verification is pending):

    python -m venv .venv-desktop
    & .\.venv-desktop\Scripts\python.exe -m pip install -r requirements-desktop.txt
    & .\.venv-desktop\Scripts\python.exe -m pip install -r requirements.txt
    & .\.venv-desktop\Scripts\python.exe launcher.py

Linux:

    python3 -m venv .venv-desktop
    .venv-desktop/bin/python -m pip install -r requirements-desktop.txt
    .venv-desktop/bin/python -m pip install -r requirements.txt
    .venv-desktop/bin/python launcher.py

The second installation command is optional and enables the existing PDF format
support. A Linux desktop needs a working Qt platform/display; the tests below
use Qt offscreen. The existing `Install.ps1` is a core installer, not an installer
for the desktop candidate. Run the launcher from the source checkout. No EXE,
system installer, auto-start, service or additional Qt license grant is included;
review Qt/dependency distribution requirements before shipping a packaged binary.

On macOS, system aliases such as `/var/folders` and `/tmp` may have symbolic-link
ancestors. Use `pwd -P` from the intended directory to see the physical absolute
path (for example, under `/private/var` or `/private/tmp`), review it, then choose
that physical path explicitly for both the store and source. Redirected paths
remain rejected; the app does not automatically follow untrusted links.

## First use with synthetic files

1. Create a new empty directory for the data store and a different directory
   containing a synthetic document, such as a TXT file with “violet sample”.
   Do not use the live AI workspace or a home/drive root.
2. Select the dedicated store directory in the launcher and click **Open selected
   store**. Merely choosing the directory does not initialize it. The launcher
   ignores inherited `AI_MEMORY_HOME`; a real store is selected explicitly.
3. Enter a lowercase project slug and source label, then select your approved
   document directory. Check the approval box and click **Index / sync selected
   folder**. Approval is consumed by that one operation and resets if the
   directory, project or label changes.
4. The operation runs in a background Qt thread. It displays the actual core
   counts and complete/partial/offline result. During an operation, the scope,
   search and export controls are disabled. Close is refused until the local
   operation completes; there is no cancel-mid-transaction button.
5. Search for “violet”. The bounded FTS query returns up to eight records in the
   chosen project. Select a result and click **Preview selected**. The preview
   includes the selected record content, ID, revision, logical source reference,
   source version, chunk number and cached/available state. A logical source is
   not an external URL or an unrestricted file opener.
6. **Project context** shows up to eight recent note summaries from the same
   project through the existing context API. It does not generate an LLM summary.
7. Return to the selected context tab, review the exact text and click **Save
   selected context as JSON**. Choose a new .json file outside the private store.
   Export includes this one reviewed record and bounded references, not an entire
   project, database, or hidden register of absolute folder roots. The original
   document body may itself contain sensitive text or paths. No external send
   or automatic clipboard action occurs. Existing files are never overwritten.
8. The language switch changes the interface between English and Russian; it
   never translates or modifies stored text.

## Check a question against a saved snapshot

Run the following from the checkout with the desktop environment active.
The test uses real Qt controls offscreen, temporary files, the operator CLI and
a local MCP stdio process. It supplies file picker choices automatically.

    python -B -m unittest -v test_launcher_ui.LauncherUITests.test_question_to_source_and_offline_snapshot

1. Two synthetic projects use the same label `docs` and path `decisions/label.md`.
   Demo A contains `ЛАДОГА-17`, Demo B contains `СЕВЕР-99`. The operator indexes
   both. The MCP profile `reviewer` has read access only to `demo-a`.
   The desktop runs as the local operator and is outside this MCP restriction.
2. Search Demo A for “Какой код утверждён для этикетки?” (Which label code was
   approved?). This is a keyword search. Preview the match and check the path,
   chunk 1, source version 1 and text. MCP returns the same reference in
   `memory_search` and `project_context.related`. Use `memory_read` for the text.
   Demo B requests and its record ID in Demo A must be denied.
3. Save the selected context once. Change A to `ЛАДОГА-18`, approve another
   sync and search again. The first source shown is now version 2. A new chunk
   can still be at record revision 1. Preview lists additional sources.
4. The saved `iknow-kostcore-context-v1` JSON stays byte-for-byte unchanged.
   Its format version, record revision and source version are separate.
   For a mobile check, select that local file offline, review it, confirm the
   target project and restart the app. Expect a snapshot of `ЛАДОГА-17` at
   source version 1. A new desktop search reads the latest index. The desktop
   test does not run a mobile app.

FTS matches any query term by prefix. A search for `ЛАДОГА-17` can still
find the new text via the shared word. Check the returned passage and
source version before relying on a match.

### If someone else updates the index

Leave the preview for `ЛАДОГА-17` open. In another launcher using the same store,
resync the changed file with the same project and source label. Try exporting
the old selection in the first window. No new file should appear. Search again,
preview `ЛАДОГА-18` and save it to a new file if needed.

After file selection the launcher compares the reviewed v1 payload with the
current indexed record, including the displayed source references, versions and
statuses. A mismatch clears the selection. This checks the index at one point
in time. It cannot detect edits that have not been indexed or prevent a change
after the check. A reviewed cached entry retains its unavailable or error status.
Existing snapshots never refresh automatically.

## Safety and scope

- Select only data you are authorized to index. The SQLite database and backups
  are not encrypted by the app. Retention and deletion limits remain those of
  the core: archiving/unindexing is not physical erasure.
- A dedicated root must be an existing ordinary directory, empty or containing
  only the four core folders. No redirected root/ancestor, no silent use of the
  environment's store, and no reuse of a replaced directory identity. These are
  conservative local safeguards, not a sandbox against concurrent hostile
  filesystem manipulation.
- The GUI does not grant, change, test or start MCP permissions or clients. If
  the operator has already enabled this project, those clients may retrieve
  indexed content. The explicit approval warning explains this before sync.
- FTS only. A configured embedding model is rejected rather than silently
  contacting it or clearing vectors. No API/token, connected account,
  cloud synchronization, browser integration, server port or remote control.
- Folder sync follows the existing safe-containment, supported file and size
  limits in [FOLDER_SYNC.md](FOLDER_SYNC.md). Offline/partial/error results are
  shown as such; preserved cached text is not claimed to be a current snapshot.
  No continuous timer or bulk filesystem monitoring is enabled.
- Search/preview context are bounded. The selected preview is a reviewed
  snapshot of record/version and source status at read time; exported data is
  not live synchronization. A concurrent external change may require re-search.
- No voice, OS settings, PC control, Android APK, glasses, multi-account sharing,
  or other mockup features are represented as implemented in the launcher.

## Next extension: sharing a project (planned; not in P0)

The requested future “Share project” operation should create a separate protected
HTTPS link only for the selected, explicitly approved project, read-only by
default, with expiry and revocation. An optional custom domain/subdomain belongs
to a separately authorized and tested deployment. Display exactly what is shared
and with whom, scoped access and audit; verify expiry, revocation and no cross-
project access before any rollout. P0 deliberately has no server, link issuance,
network transport, public port, domain configuration or pretend sharing button.
The bounded logical source-reference and context bundle are the candidate
interfaces for that later design; do not expose absolute local paths.

## Verify

With the optional desktop dependencies installed:

    QT_QPA_PLATFORM=offscreen python -B -m unittest -v test_launcher_backend test_launcher_ui
    python -B -m unittest discover -v
    python -B -m unittest -v integration

In PowerShell use `$env:QT_QPA_PLATFORM='offscreen'` before the test command.
The Qt tests exercise real controls with synthetic local files and substitute
only file-chooser selections and one deterministic timing gate. Without the Qt
dependency, GUI-only tests are skipped; backend and core tests remain usable.
Run the optional integration tests with the existing test dependencies.

Platform release status: Linux Qt offscreen verified on the candidate. A native
Windows GUI launch and desktop interaction test are still required before
announcing a Windows release; the earlier core verification is not GUI evidence.
