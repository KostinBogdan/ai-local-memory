# Android companion acceptance / Приёмка

## Previous preview baseline

- `bash scripts/test-core.sh`: 79/79 dependency-free state machine and desktop import checks. OpenJDK runtime 21, built-in compiler module (no CLI javac/ct.sym); JDK17 CI will use --release 17.
- `bash scripts/verify-source.sh`: Java grammar parse (including Activity), XML parse, manifest no requested permissions, backup disabled, no background components, explicit intents, shell syntax.
- The author executor lacked the Android SDK; a subsequent official [CI run 53109351045](https://github.com/KostinBogdan/ai-local-memory/actions/runs/53109351045) built revision `5dde7b3`, compiled resources and DEX, verified APK v2/v3 debug signature and zero manifest permissions. APK SHA-256: `d1bdbf9002850406b6e89c563239badc4d718584e5ec8af9af6aea42bae0f884`. Emulator/hardware/runtime tests remain pending.

## Manual emulator / real Android phone tests (pending)

| # | Action | Acceptance |
|---|---|---|
| 1 | Launch on supported OS offline | opens without glasses or sign-in; no permission dialog |
| 2 | Portrait 390×844, landscape and tablet | composer and + reachable, sources readable; two panes only on wide layout; insets/keyboard do not cover controls |
| 3 | Type draft, rotate, return after app restart | project-specific text survives; source permissions/input state revalidated |
| 4 | Choose a synthetic TXT, photo, video and audio via system picker | metadata only until explicit thumbnail preview; reject inaccessible URI with understandable status; cancel no changes |
| 5 | Preview selected synthetic photo/video | thumbnail only when chosen provider supports; no persisted pixels/URI or external AI send; API26–28 metadata only |
| 6 | Remove, 5-attachment cap, oversized/long text | count limit clear; size metadata never implies upload; 3000 chars bound; draft preserved |
| 7 | Choose source, link-only, preview/confirm | exact project, text, chosen metadata, links and optional excerpt; no hidden source; queue state “not sent” |
| 8 | Switch active project, restart, return | no cross-project draft/queue/context; stale confirmation rejected |
| 9 | Save one synthetic packet, export to local Documents | selected text/metadata only; no raw attachment or content URI in export; user chooses provider and location |
| 10 | Export cancel / provider write failure | no false success; partial-file caution if write fails |
| 11 | Simulated camera / text commands | only synthetic metadata in simulator; capture asks again; unsupported adapter has no capabilities; shell command ignored |
| 12 | Phone camera intent | user confirmation opens camera; cancel no data; returned thumbnail only memory; after restart reselect |
| 13 | Permission denial or absent camera | fallback text/metadata unaffected; no forced permissions or automatic background activity |
| 14 | Clear one project | confirmation; other project unaffected; original and exported files untouched |
| 15 | Private file damaged / disk unavailable | original file not silently overwritten; save status truthful; export possible |
| 16 | Check APK permissions, process/network on stable emulator | no INTERNET, CAMERA, MIC, Bluetooth, broad storage; no background recordings or transport; verify selected provider separately |
| 17 | Pair real Ray-Ban Meta/DAT or supported XR (future) | explicit pairing and capability negotiation on actual device, foreground only, no unselected photo/audio, user review per export; don't pass this test until verified |

## RU — перед установкой тестировать

До выпуска: реальная сборка API35, проверка подписи SHA256 и manifest, Android emulator/телефон API26–35, открытие без очков, поворот/клавиатура, отмена picker и capture, чтение реального preview только по действию, изоляция проекта/очереди/экспорта, ошибка диска, права и отсутствующая камера. Затем отдельно официальное подключение конкретной модели очков с подтверждением пользователя и проверкой каждой поддерживаемой возможности. Не выдавать симулятор или debug build за готовую интеграцию. Перед использованием реальных данных сначала проверить на синтетических файлах.

## Desktop import compatibility checks / Импорт снимка ПК

The positive JSON fixture in CoreTest comes from the actual desktop make_bundle function with synthetic data (v1 schema), including manual, indexed, unavailable and redacted source references. Actual app V1 binary state was generated from the exact previous LocalWorkspace source, then read by the updated V2 model. Portable tests validate full text and provenance, path restrictions, strict schema/UTF-8/depth, duplicate keys, invalid data rejection, explicit local destination, source/queue isolation, duplicate record/version handling, queue cap, deletion and V1→V2 migration.

Remaining device acceptance:

1. Tap Snapshots from PC, cancel picker; no state mutation.
2. Select one synthetic v1 desktop JSON locally; check full preview, title, source status/date/version. Embedded URL in body must not navigate. Confirmation disabled until a local project is chosen.
3. Choose a different local destination deliberately, save, then verify both projects; previous draft and send queue untouched. Restart and verify local snapshot remains with unverified label.
4. Try malformed UTF-8/JSON, duplicate unknown keys, 128 KiB + 1 byte, path traversal/absolute path. No import and no leak in error text.
5. Rotate or switch project during selection/reading; confirm stale interaction is safely discarded or requires new explicit selection. On cancellation or permission error no unintended import.
6. Reimport same origin/version; old copy unchanged. Delete one snapshot through confirmation. Source files remain unchanged.
7. On a fresh test channel with the same stable developer certificate, test an in-place v1-to-v2 upgrade and verify a synthetic draft, queue and snapshot survive. Current CI debug keys differ; this is NOT a verified upgrade path. Android Backup is disabled and single-packet export is not a full backup: do not uninstall an existing copy merely to test a newer APK.

RU: APK ревизии `5dde7b3` уже собран и проверен в CI. Далее выполнить описанные проверки на тестовом Android, сначала на синтетических данных. Импорт одного выбранного JSON создаёт неподтверждённую локальную копию; URL и команды не выполняются, доступ к очкам, облакам и ПК не предоставляется. Проверка миграции реальных установок требует одинакового сертификата. Не удалять существующую копию: Android Backup отключён, экспорт одного пакета не заменяет полную резервную копию.

## P0 provenance regression / Проверка происхождения снимков

Run `bash scripts/test-core.sh` and `bash scripts/verify-source.sh` from android/.
The revised core covers 106 checks. This includes restoring a V2 fixture
created by a27e5542, rejecting incomplete new imports, and reopening two
snapshots whose only difference is the source revision. Device tests remain pending.

Use a synthetic plan.txt. Index it, export its document, then append only a
newline and index again. Export the same record. Check that the local destination
shows distinct source versions and labels, the earlier body survives restart,
and deleting one confirmed copy leaves the other. Confirm the other project,
draft and queue are unchanged. Try the same JSON with its sources removed.
No document should be added. A regular project note without sources must work.

Для ручной проверки экспортируйте тестовый plan.txt, добавьте перевод строки,
повторите индексацию и экспорт. При неизменном тексте карточки должны показывать
разные версии источника. Перезапустите приложение и удалите одну копию
с подтверждением. Проверьте вторую копию, другой проект, очередь и черновик.
Документ без источников должен отклоняться, обычная заметка должна открываться.
Проверки на устройстве ещё предстоят.
