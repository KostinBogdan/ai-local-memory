# IKNOW KOSTCORE · Android companion — 0.1.0-alpha

**Status: Android 0.1.0-alpha preview; the desktop-context import revision `5dde7b3` was compiled and debug-signed in [verified CI](https://github.com/KostinBogdan/ai-local-memory/actions/runs/53109351045).** The native Android source, local data model and capability contract are implemented. The pure-Java core passed 79 automated checks; installation and interactive use on an emulator or physical device remain unverified. No Meta DAT / Jetpack XR integration, recording, pairing, remote model requests, PC connection or physical-glasses tests have been made.

## What this version does

- Same project picker, question/notes, attachment button, selected source links and explicit review as desktop. A narrow or portrait display stacks panels; wide/landscape places them side-by-side. Short response cards are a preparation for display glasses.
- Android system document chooser for an arbitrary file, document, photo, audio or video. Only selected metadata enters the draft and local queue. A second explicit action can request an image/video thumbnail (Android 10+, if the provider supports it). Other files show metadata only. No raw file bytes, provider URIs or generated thumbnails are stored in the workspace or exported.
- Explicit single phone-camera intent; only the returned thumbnail is held in RAM. The system camera app is a separate app. User deliberately opens it; no application CAMERA permission, background capture, video or microphone.
- Local project-scoped drafts, synthetic sources, reviewed packets, bounded queue, restart-safe atomic private storage, user-confirmed text export and removal. Attachment metadata survives reopening, but file access must be selected again. No provider URI grants are persisted. Queue is local only, **not an automatic upload queue**.
- Text-command simulator (Russian/English): find a source, brief summary, capture (requires a separate prompt/button and a suitable capability), stop and repeat. No microphone, speech recognition or TTS, no remote answer generation and no arbitrary commands.
- Adapter contract: phone (optionally one-shot phone camera); fake wearable (synthetic metadata only); Meta DAT and Android XR adapters explicitly report unavailable and expose NO capabilities. The app works without glasses.

## Import one desktop context snapshot (v1)

The **Snapshots from PC / Снимки с ПК** card accepts the exact single-record package produced by desktop launcher `make_bundle`, format `iknow-kostcore-context-v1`. The user chooses one local file through the Android system document chooser. The app reads at most 128 KiB from that selected URI, validates strict UTF-8/JSON and the bounded v1 schema, then displays ID, original project, kind/title, full body (up to 16,000 Unicode code points), record version/timestamp, notice and up to 16 logical relative sources with source version/status/chunk. All text is inert, including URLs or command-looking phrases. Absolute paths, traversal, source URLs, malformed/redacted path fields, duplicate keys, unknown fields, excessive nesting/count/length and invalid UTF-8 are rejected. The restrictive portable subset rejects control/bidi characters and nonportable source path syntax; it does not silently truncate accepted records.

The user must explicitly choose **one local destination project**, regardless of the untrusted origin project name, and confirm copy. The imported item is a separate **unverified, potentially stale snapshot**, not a trusted source, upload/AI request, directory permission, wearable request, or automatic draft replacement. Imported metadata is not opened, dereferenced, executed or automatically transmitted. The original source file and PC record are unchanged. Within one local destination an identical record revision and source set is rejected. A changed source revision or status can be saved as a separate snapshot. Five snapshots per local project, 128 KiB each; the total private store remains bounded. A user-confirmed deletion or project-clear removes only local copies. Imported snapshots are currently viewable local records, not regular send-queue entries; future context selection/export is a separate deliberate feature.

Private store v2 reads the previous v1 app state on upgrade and preserves old queue/draft in core tests. A real in-place update must also use the same signing certificate; the CI debug keys are ephemeral and differ between builds. Do not remove an existing installation merely to test a new APK: Android Backup is disabled, and the explicit one-packet text export is not a full backup. Use a fresh test device/profile or plan a separate test package with a stable development certificate. A selected Android provider may itself be cloud-backed; pick a local file for offline use.

## Privacy and limitations

Application manifest declares no permissions, INTERNET, Bluetooth, CAMERA, microphone or broad storage permissions; no background service or receiver. App backup is disabled. Local text/metadata are stored in private app storage, not separately encrypted. An external system file picker/provider can be a cloud provider; the user must choose a local destination for offline export and understand that the provider may sync. Only explicit selection triggers query or thumbnail access; there is no app network transport or PC link. If an export fails, check the selected document: partial text may have been written. No silent retries or sends.

Synthetic project names and source links are illustrations, not imported desktop memory. No real data ingestion by default. Display glasses and screenless glasses have different capabilities; do not infer camera, audio, display, or microphone support from a product name. Any real SDK session must verify device, pairing, capability, foreground session, permission and user action. No background stream/recording.

## Reproducible Android build

Native Java (no additional runtime libraries). Android Studio or SDK CLI must already be installed with the relevant licenses legitimately accepted by the user/host. Do not bypass license acceptance. Verified tool compatibility from [official AGP 8.7 release notes](https://developer.android.com/build/releases/agp-8-7-0-release-notes):

- Android Gradle Plugin **8.7.3**, Gradle **8.9**, JDK **17**.
- compileSdk 35 / targetSdk 35; minSdk 26; Gradle build tools **34.0.0**.
- No Gradle wrapper binary included. Install exact Gradle 8.9 from [Gradle official releases](https://gradle.org/releases/), verify its published checksum, or use Android Studio with compatible Gradle. [Android Studio](https://developer.android.com/studio), [Android SDK manager](https://developer.android.com/studio/intro/update#sdk-manager).

After installing SDK platform 35 and Build Tools 34.0.0, set `JAVA_HOME` to JDK 17, `ANDROID_SDK_ROOT` to the SDK root (or local.properties `sdk.dir`), then from this project directory:

```sh
gradle --version           # confirm 8.9 and JVM 17
gradle :app:assembleDebug
```

Expected Gradle path: `app/build/outputs/apk/debug/app-debug.apk`. The current verified APK was built by the CI alternative below, not by a local Gradle invocation. Test on a fresh emulator or test phone. No user production signing key or credentials required for debug. Release signing/store publishing is out of this scope.

### Isolated, no-Gradle CI alternative

`scripts/build-debug-ci.sh` uses installed Android platform 35, **Build Tools 35.0.0**, JDK 17, aapt2/javac/d8/zipalign/apksigner. It never downloads SDK or accepts terms. The root workflow `.github/workflows/android-preview.yml` uses GitHub-hosted Ubuntu 24.04 standard runners, official checkout/upload actions, read-only permissions, timeout 10 minutes, no secrets. It runs core tests, compiles debug APK and verifies signature/manifest permissions. [CI run 53109351045](https://github.com/KostinBogdan/ai-local-memory/actions/runs/53109351045) succeeded for code revision `5dde7b3`; the artifact contains the APK, checks and SHA-256, with verified v2/v3 signature and no declared permissions. Temporary ephemeral keys are not uploaded. The different debug certificates mean a subsequent APK cannot be assumed to update a prior one in place; do not uninstall a user's existing copy to test. No physical/emulator test yet.

## Checks here

```sh
bash scripts/test-core.sh
bash scripts/verify-source.sh
```

79/79 portable state/command/capability/import tests passed. Java grammar and XML/manifest permission policy checks run separately. Android SDK compilation, DEX packaging and debug signature verification succeeded in [CI for `5dde7b3`](https://github.com/KostinBogdan/ai-local-memory/actions/runs/53109351045). APK SHA-256: `d1bdbf9002850406b6e89c563239badc4d718584e5ec8af9af6aea42bae0f884`. Runtime/device acceptance remains pending. See TESTING.md.

## Official integration references (future)

- [Meta Wearables Device Access Toolkit](https://developers.meta.com/wearables/device-access-toolkit/) and [official Android DAT SDK repo](https://github.com/meta/meta-wearables-dat-android): phone companion with supported AI glasses, explicit paired session. No arbitrary Android APK installed onto ordinary Ray-Ban Meta.
- [Jetpack XR SDK](https://developer.android.com/develop/xr/jetpack-xr-sdk) and [glasses first activity](https://developer.android.com/develop/xr/jetpack-xr-sdk/glasses/first-activity): supported projected audio/display glasses and separate Android XR device capabilities.
- [Android storage access framework](https://developer.android.com/training/data-storage/shared/documents-files), [common intents](https://developer.android.com/guide/components/intents-common).
- [GitHub runner images · Ubuntu 24.04](https://github.com/actions/runner-images/blob/main/images/ubuntu/Ubuntu2404-Readme.md), [billing and usage](https://docs.github.com/en/actions/concepts/billing-and-usage). Reconfirm runner availability and billing before starting.

---

# Русский · Android companion

**Состояние: Android 0.1.0-alpha preview с импортом контекста с ПК, ревизия `5dde7b3`, собрана и подписана тестовым ключом в [CI](https://github.com/KostinBogdan/ai-local-memory/actions/runs/53109351045).** Нативный интерфейс KOSTCORE: проект, чат/вопрос, кнопка «+», вложения, источники, проверка и очередь. Узкий экран — одна колонка, широкий — две. Реальный телефон, эмулятор и очки ещё не проверены.

- Системный выбор файла/документа/фото/видео/аудио; метаданные видны и удаляются. Для фото/видео пользователь может явно запросить thumbnail у выбранного провайдера (Android 10+, если поддержано). Остальные форматы — метаданные. Байты и URI не попадают в экспорт или очередь.
- Снимок телефона — только отдельное действие через штатную камеру, с возвратом уменьшенного изображения в оперативную память. Никакого фонового сбора. «Симулятор очков» добавляет синтетическую карточку без камеры.
- Черновики и очередь строго по проекту, точная проверка перед локальным сохранением, сохранение в приватный файл, восстановление после запуска. Старые источники в примере вымышлены. Экспорт одного текстового пакета возможен через системный диалог, только по действию пользователя.
- Парсер «найти / прочитать кратко / сделать снимок / остановить / повторить» работает без микрофона; реальное распознавание/озвучивание пока не реализованы. Адаптеры Meta DAT и XR не предоставляют никаких возможностей до настоящей интеграции и тестов.
- Нет разрешений INTERNET, CAMERA, микрофона, Bluetooth или широкого доступа к диску. Backup отключён. Локальный текст/метаданные не шифруются отдельно. Провайдер Android может быть облачным, поэтому для офлайн-экспорта выбирайте локальную папку; само приложение не устанавливает сетевых соединений.

**Сборка:** для локальной сборки требуется Android SDK Platform 35, Build Tools 34.0.0, JDK 17, Gradle 8.9 с AGP 8.7.3. После установки и принятия условий самим владельцем: `gradle :app:assembleDebug` в папке проекта. В отдельной ветке `android-preview` [GitHub Actions уже собрал APK](https://github.com/KostinBogdan/ai-local-memory/actions/runs/53109351045), проверены SHA-256 и подписи v2/v3, разрешения в manifest отсутствуют. Тестовые ключи каждой сборки различаются. Не удаляйте установленную версию ради обновления: Android Backup отключён, экспорт одного текстового пакета не является полной резервной копией. Для проверки используйте чистое тестовое устройство/профиль или отдельный тестовый пакет со стабильным сертификатом.

### Импорт одного desktop-снимка с ПК

На экране «Снимки с ПК» нажмите «Импорт снимка JSON с ПК» и выберите **один локальный** JSON, экспортированный десктопным KOSTCORE. Просмотр показывает исходный проект/ID, тип, заголовок, весь допустимый текст, версию/дату, относительные логические источники и их состояние; данные неподтверждённые и могут устареть. До 128 КиБ корректного UTF-8 JSON v1, до 16 000 символов тела и 16 источников; ошибочные, дублирующиеся поля, лишняя структура, абсолютные пути, URL в пути, traversal, управляющие/bidi и не переносимые пути отклоняются. Текст и URL внутри тела отображаются как обычный текст, не запускаются.

После просмотра **самостоятельно выберите локальный проект** и подтвердите копирование. Название проекта из файла никогда не означает разрешение на доступ. Снимок хранится отдельно от черновика и обычной очереди, не получает прав, не становится доверенным источником MCP, не отправляется автоматически. До пяти снимков в каждом проекте. Повтор той же версии записи с теми же источниками отклоняется. Изменение версии или статуса источника можно сохранить отдельной копией. Удаление действует только на локальную копию. Сохраняются старые данные v1 при обновлении до v2, обратная совместимость старого приложения с v2 не предусмотрена. Системный SAF-провайдер может быть облачным, поэтому выбирайте локальный файл.

**Подключение очков:** обычные Ray-Ban Meta не принимают произвольный APK. Companion ставится на телефон; дальнейшая официальная интеграция через Meta DAT, отдельное разрешение устройства, capability per model и явная активная сессия. Android XR работает со своими поддерживаемыми моделями и официальным интерфейсом телефона/гарнитуры. Не собирать фото/аудио в фоне; связь с ПК, локальной памятью и AI — будущий аутентифицированный этап, не открытый порт.

79/79 автоматических проверок прошли; сборка Android SDK, DEX и подпись подтверждены в CI для `5dde7b3`. Приёмка на эмуляторе/телефоне, реальная миграция между подписанными версиями и работа с очками ещё не проверены. См. TESTING.md.

### P0 · Source-aware snapshots / Снимки и источники

A new v1 document must include 1–16 references and an explicit boolean
`sources_truncated`. Every reference has all six desktop keys, including explicit
nulls for manual or redacted fields. Non-document notes may omit both fields
or supply an empty array and false. The private V2 reader retains old incomplete
copies with a warning. They cannot be imported again as valid documents.

Deduplication within the selected destination uses original project, record ID,
record version and a SHA-256 digest of the sorted, length-prefixed reference
metadata including multiplicity and truncation. The short card label is for
display only. Desktop v1 does not export the original file hash. No label proves
authenticity or freshness. The older app cannot reopen a V2 store containing
two copies that it considers the same record revision. Do not downgrade in place.

Для нового документа v1 обязательны 1–16 источников и логический флаг
`sources_truncated`. Каждый источник содержит шесть полей, в том числе явные
null для ручных и скрытых ссылок. Заметки допускают отсутствие обоих полей
либо пустой список с false. Ранее сохранённые неполные копии остаются
доступны с предупреждением. Повторно импортировать их как полные документы нельзя.

В выбранном проекте сравниваются исходный проект, ID, версия записи и SHA-256
от отсортированных метаданных всех ссылок с учётом повторов и усечения.
Сокращённая метка нужна только для отображения. Desktop v1 не передаёт хеш
исходного файла. Подлинность и свежесть офлайн не подтверждаются. Старая
сборка может не прочитать V2 с двумя снимками одной версии записи, поэтому
не откатывайте её поверх существующего хранилища.
