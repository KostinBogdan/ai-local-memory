# IKNOW KOSTCORE — local MCP access profiles (P0 preview)

[Русский](MCP_PROFILES.ru.md)

Local profiles separate what **an owner-configured stdio server process** can do
inside approved projects. A profile is selected by the local operator in the
process launch arguments; it is not an identity string supplied by the model.

| Grant list | MCP operations permitted within each listed project |
| --- | --- |
| `read_projects` | memory_search, memory_read, project_context, project-specific memory_status |
| `write_projects` | memory_save, memory_update, session_summary (notes only) |
| `archive_projects` | memory_delete (notes only, still requires confirmed=true) |

Write and archive lists must each be subsets of read. Archive is independent
of note writing. Profile names and project slugs use lowercase ASCII letters,
digits, hyphens and underscores; the first character must be a letter or digit;
maximum 64 characters. No wildcard project or implicit grant; empty lists
grant nothing. Read-only here means no note writes or archives, not no database
writes: read/search still write the existing audit entries. The CLI remains the
local operator's full-access tool.

## Test with a new private data directory

Use a fresh throwaway directory, never your production store. With the reviewed
Python environment in the source checkout, set the absolutely located
AI_MEMORY_HOME as in the main README, then run as the local operator:

```text
python memory_cli.py init
python memory_cli.py profile-list
python memory_cli.py profile-set reader --read demo --confirm-model-access
python memory_cli.py profile-set writer --read demo --write demo --confirm-model-access
python memory_cli.py profile-set archivist --read demo --archive demo --confirm-model-access
python memory_cli.py profile-list
```

Repeated --read, --write and --archive options cover multiple projects. Each
profile-set replaces the complete named profile, not merges grants from the old
one. Explicit confirm-model-access is required since these selected project
records may be retrieved and sent to a model provider. Do not select sensitive
or unapproved projects. No profile is enabled automatically.

Configure each **local** MCP client's stdio launch separately. Example using
fictional paths (substitute your actual private root and Python path):

```json
{"mcpServers":{"local-reader":{
  "command":"D:/example/code/.venv/Scripts/python.exe",
  "args":["D:/example/code/server.py","--profile","reader"],
  "env":{"AI_MEMORY_HOME":"D:/example/private-data"}
}}}
```

For a writer use its separately configured launch arguments ending
`"--profile","writer"`. The profile is fixed for the process by this argument.
The server does not read a profile from clientInfo, JSON-RPC requests, tool
arguments, or AI_MEMORY_PROFILE. An unknown explicit profile fails at process
startup. In profile mode an omitted profile grants no project access. The
unchanged list of known tool names describes the interface, not the grants;
a denied call returns a tool error. A connectivity status without project
only says that the process is alive.

In the reader session try memory_search/project_context/memory_read in demo.
A memory_save/update/session_summary/delete request must fail. In the writer
session try a synthetic note, then reduce the writer to read-only while it is
running:

```text
python memory_cli.py profile-set writer --read demo --confirm-model-access
python memory_cli.py profile-revoke writer
python memory_cli.py profile-list
```

The next authorized project operation sees the current configuration; deleting
the profile denies its existing process and future launches. Recreating the
same name explicitly can restore access to a still-running process. For an
irrevocable session cutoff, terminate that process as well and use a new name.
Revocation cannot cancel an already-running operation or recall text already
sent to a model. It does not erase the stored data.

## Legacy configuration and explicit migration

A valid existing setup without the mcp_profiles key keeps the v0.1.0 mode:
mcp_allowed_projects permits reads and note writes, and mcp_archive_projects
is an additional archive gate. This is intentionally not called read-only.
No upgrade silently grants permissions, migrates the settings, or changes
existing client launch configuration. A fresh setup with no grants is denied.

Before migrating an existing store, inspect its current grants and preserve a
private backup of settings. The following **explicit** command revokes *all*
legacy grants and creates only the stated reader profile:

```text
python memory_cli.py profile-set reader --read demo --migrate-legacy --confirm-model-access
```

It refuses if legacy grants already exist and --migrate-legacy is omitted.
The operator must then deliberately recreate any other required profiles and
update local client configurations with their launch arguments. Previously
running unprofiled clients lose project access on the next permission check;
a restart lets them use newly configured profile arguments. The empty
mcp_profiles object remains after revoking the last profile: no legacy fallback.
Do not restore old broad settings as an automatic rollback.

Profile mode is not mixed with nonempty legacy allowlists.
Its commands are profile-list, profile-set and profile-revoke.
The older allow-mcp/deny-mcp commands refuse in profile mode so they cannot
silently change or bypass a profile. The optional old Register-Codex.ps1 helper
does not select a profile; use a reviewed explicit local client configuration
instead.

A valid profile-mode config resembles this (CLI is preferred to manual edits):

```json
{
  "mcp_allowed_projects": [],
  "mcp_archive_projects": [],
  "mcp_profiles": {
    "reader": {
      "read_projects": ["demo"],
      "write_projects": [],
      "archive_projects": []
    },
    "writer": {
      "read_projects": ["demo", "other"],
      "write_projects": ["demo"],
      "archive_projects": []
    }
  }
}
```

Unknown/missing profile grant keys, non-list/duplicate/invalid slugs,
write/archive projects outside read, duplicate JSON object keys and conflicting
nonempty legacy lists fail closed. Malformed config at launch prevents startup;
invalid live config denies project operations until repaired. All supported CLI
settings writers reread current settings after acquiring the exclusive .new
temporary file, validate and atomically replace the settings. A busy/stale
temporary file refuses a write rather than stealing another writer's lock.
If interrupted, repair only after verifying that all settings writers are
stopped; never blindly remove a lock.

## Security boundary and limits

- These profiles constrain local **MCP operations**, not the OS user. Processes
  with the same OS identity and filesystem access can read/alter the SQLite
  database, edit settings, launch another process under another profile, or use
  the operator CLI. Profile names are not secrets, credentials or remote-client
  authentication. For separate trust domains use separate OS identities/data
  roots with access controls; do not make this stdio process a public or remote
  endpoint. Do not give the model arbitrary local command execution.
- A grant covers all current and subsequently indexed records of its approved
  project; it is not a per-file/source ACL. Use separate projects for distinct
  data scopes and check the destination profile before folder indexing.
- The archive flag is a local-owner capability plus a client assertion
  confirmed=true, **not an independent human approval prompt for each call**.
  Do not grant archive unless needed; archive is not physical removal.
- A note selected for reading may contain up to 16,000 characters; this is not
  a bounded-note excerpt feature or guaranteed data-loss prevention. Source
  documents retain their existing chunk limits. The client/model may retain
  retrieved content. The local store, settings and backups remain plaintext.
- The existing audit records operations/project IDs; it does not yet attribute
  operations to the launch profile or record profile changes.
- Permission checks occur at the start of each operation. A local privileged
  administrator or malicious process with the same OS identity is outside this
  boundary; manual settings writes or OS filesystem manipulation are not
  coordinated by the CLI lock. Stop settings writers before manual repair.

## Future project sharing (P1/P2 design only)

The future "Share project" button must be a separate feature, not a way to
expose the local stdio process or reuse local profile names as authentication.
A project owner would explicitly choose the individual project and approved
folders/data, recipient and role. Default to read-only; any write/archival
role needs an explicit owner decision. Preview exactly what can be accessed,
including future synchronized records if enabled, and require a scoped
invitation before sharing. Invite links should be HTTPS, high-entropy,
short-lived, single-use, redeemed against an authenticated recipient and
revocable before acceptance. Accepted grants should be separately listed,
audited and revocable; authentication, TLS, per-operation authorization,
rate limits and invitation replay protection are mandatory.

No inbound PC port, raw filesystem access, arbitrary shell, full-store
exposure or automatic synchronization to another person's account. A
trusted official secure tunnel or a separately authorized self-hosted relay
could carry the scoped service after a threat model and independent tests.
A custom HTTPS hostname/subdomain or own domain is optional; purchasing
hosting, changing DNS, publishing an endpoint, or widening data access
requires a separate decision and authorization. None of this network
feature, remote identity or invitation infrastructure exists in P0.

## Verification

Run the new synthetic regression suite and existing tests in an isolated source
checkout:

```text
python -B -m unittest -v test_mcp_profiles
python -B -m unittest discover -v
python -B -m unittest -v integration
```

No external server, cloud, actual launcher, installation helper, live registry,
or remote-client authorization was implemented or tested here. Linux synthetic
test results are separate from previous Windows baseline verification.
