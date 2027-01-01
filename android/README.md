# IKNOW KOSTCORE · Android companion — 0.1.0-alpha

**Status: Android 0.1.0-alpha source increment; the initial APK has built in CI, this import version has not yet been compiled.** The app is the same KOSTCORE project/chat/context/attachment/review model adapted to phone and potentially wearable displays. The native Android source, local data model and capability contract are implemented. The pure-Java core passed automated checks; the platform Activity and resources must still be compiled with the Android SDK and tested on a device. No Meta DAT / Jetpack XR integration, recording, pairing, remote model requests, PC connection or physical-glasses tests have been made. No SDK terms have been accepted on the developer's behalf.

## What this version does

- Same project picker, question/notes, attachment button, selected source links and explicit review as desktop. A narrow or portrait display stacks panels; wide/landscape places them side-by-side. Short response cards are a preparation for display glasses.
- Android system document chooser for an arbitrary file, document, photo, audio or video. Only selected metadata enters the draft and local queue. A second explicit action can request an image/video thumbnail (Android 10+, if the provider supports it). Other files show metadata only. No raw file bytes, provider URIs or generated thumbnails are stored in the workspace or exported.
- Explicit single phone-camera intent; only the returned thumbnail is held in RAM. The system camera app is a separate app. User deliberately opens it; no application CAMERA permission, background capture, video or microphone.
- Local project-scoped drafts, synthetic sources, reviewed packets, bounded queue, restart-safe atomic private storage, user-confirmed text export and removal. Attachment metadata survives reopening, but file access must be selected again. No provider URI grants are persisted. Queue is local only, **not an automatic upload queue**.
- Text-command simulator (Russian/English): find a source, brief summary, capture (requires a separate prompt/button and a suitable capability), stop and repeat. No microphone, speech recognition or TTS, no remote answer generation and no arbitrary commands.
- Adapter contract: phone (optionally one-shot phone camera); fake wearable (synthetic metadata only); Meta DAT and Android XR adapters explicitly report unavailable and expose NO capabilities. The app works without glasses.

## Import one desktop context snapshot (v1)

The **Snapshots from PC / Снимки с ПК** card accepts the exact single-record package produced by desktop launcher `make_bundle`, format `iknow-kostcore-context-v1`. The user chooses one local file through the Android system document chooser. The app reads at most 128 KiB from that selected URI, validates strict UTF-8/JSON and the bounded v1 schema, then displays ID, original project, kind/title, full body (up to 16,000 Unicode code points), record version/timestamp, notice and up to 16 logical relative sources with source version/status/chunk. All text is inert, including URLs or command-looking phrases. Absolute paths, traversal, source URLs, malformed/redacted path fields, duplicate keys, unknown fields, excessive nesting/count/length and invalid UTF-8 are rejected. The restrictive portable subset rejects control/bidi characters and nonportable source path syntax; it does not silently truncate accepted records.

The user must explicitly choose **one local destination project**, regardless of the untrusted origin project name, and confirm copy. The imported item is a separate **unverified, potentially stale snapshot**, not a trusted source, upload/AI request, directory permission, wearable request, or automatic draft replacement. Imported metadata is not opened, dereferenced, executed or automatically transmitted. The original source file and PC record are unchanged. Repeated origin ID/project/version in the same local destination is rejected; newer versions are separate snapshots. Five snapshots per local project, 128 KiB each; the total private store remains bounded. A user-confirmed deletion or project-clear removes only local copies. Imported snapshots are currently viewable local records, not regular send-queue entries; future context selection/export is a separate deliberate feature.

Private store v2 reads the previous v1 app state on upgrade and preserves old queue/draft. V2 app state does not work with the older APK; export or preserve important data before downgrading. A debug signing key changes between CI builds, so reinstall generally requires uninstalling the old APK and app-private data may be removed; import/export is not a full backup. A selected Android provider may itself be cloud-backed; pick a local file for offline use.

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

Expected path: `app/build/outputs/apk/debug/app-debug.apk` (not generated for this import increment). Build/test first on an emulator or test phone. No user production signing key or credentials required for debug. Release signing/store publishing is out of this scope.

### Isolated, no-Gradle CI alternative

`scripts/build-debug-ci.sh` uses installed Android platform 35, **Build Tools 35.0.0**, JDK 17, aapt2/javac/d8/zipalign/apksigner. It never downloads SDK or accepts terms. The root workflow `.github/workflows/android-preview.yml` is prepared for the existing KOSTCORE GitHub repo. Put this project under `android/`, copy workflow to the repo root `.github/workflows/android-preview.yml` and use **only branch android-preview**. No push has been made by the author. Manual/push branch CI uses GitHub-hosted Ubuntu 24.04 standard runner, official checkout/upload actions, read-only permissions, timeout 10 minutes, no secrets. Confirm runner contains the exact required preinstalled tools. It runs core tests, compiles debug APK and verifies signature/manifest permissions. Artifact only APK, signature/badging/permission outputs and SHA256; temporary ephemeral debug key is NOT uploaded. Each run's key differs, so uninstall a previous test build before installing a newly signed APK (this removes app-private local data; export first). Initial 0.1.0-alpha CI compilation succeeded; this import increment requires a new successful build.

## Checks here

```sh
bash scripts/test-core.sh
bash scripts/verify-source.sh
```

79/79 portable state/command/capability/import tests pass on OpenJDK 21 compiler module, with source/target 17 fallback because this executor has a stripped JRE without javac/ct.sym. Full JDK17 CI uses --release 17. Java grammar parsing and XML/manifest permission policy checks run separately; Android API resolution/DEX packaging and phone UX remain gated on SDK build/device tests. The initial 0.1.0-alpha APK compiled in official CI. This import increment has not been built with the Android SDK or tested on-phone yet; an updated APK is not provided here. See TESTING.md.

## Official integration references (future)

- [Meta Wearables Device Access Toolkit](https://developers.meta.com/wearables/device-access-toolkit/) and [official Android DAT SDK repo](https://github.com/meta/meta-wearables-dat-android): phone companion with supported AI glasses, explicit paired session. No arbitrary Android APK installed onto ordinary Ray-Ban Meta.
- [Jetpack XR SDK](https://developer.android.com/develop/xr/jetpack-xr-sdk) and [glasses first activity](https://developer.android.com/develop/xr/jetpack-xr-sdk/glasses/first-activity): supported projected audio/display glasses and separate Android XR device capabilities.
- [Android storage access framework](https://developer.android.com/training/data-storage/shared/documents-files), [common intents](https://developer.android.com/guide/components/intents-common).
- [GitHub runner images · Ubuntu 24.04](https://github.com/actions/runner-images/blob/main/images/ubuntu/Ubuntu2404-Readme.md), [billing and usage](https://docs.github.com/en/actions/concepts/billing-and-usage). Reconfirm runner availability and billing before starting.

---

# Русский · Android companion

**Состояние: обновление Android-исходников; исходный APK 0.1.0-alpha успешно собран в CI, но версия с импортом ещё не собрана.** Нативный интерфейс — те же сущности KOSTCORE: проект, чат/вопрос, кнопка «+», вложения, источники, проверка и очередь. Узкий портретный экран — одна колонка, широкий — две. Короткие карточки и локальный текстовый парсер предусматривают будущий режим очков без перегруженного отдельного приложения.

- Системный выбор файла/документа/фото/видео/аудио; метаданные видны и удаляются. Для фото/видео пользователь может явно запросить thumbnail у выбранного провайдера (Android 10+, если поддержано). Остальные форматы — метаданные. Байты и URI не попадают в экспорт или очередь.
- Снимок телефона — только отдельное действие через штатную камеру, с возвратом уменьшенного изображения в оперативную память. Никакого фонового сбора. «Симулятор очков» добавляет синтетическую карточку без камеры.
- Черновики и очередь строго по проекту, точная проверка перед локальным сохранением, сохранение в приватный файл, восстановление после запуска. Старые источники в примере вымышлены. Экспорт одного текстового пакета возможен через системный диалог, только по действию пользователя.
- Парсер «найти / прочитать кратко / сделать снимок / остановить / повторить» работает без микрофона; реальное распознавание/озвучивание пока не реализованы. Адаптеры Meta DAT и XR не предоставляют никаких возможностей до настоящей интеграции и тестов.
- Нет разрешений INTERNET, CAMERA, микрофона, Bluetooth или широкого доступа к диску. Backup отключён. Локальный текст/метаданные не шифруются отдельно. Провайдер Android может быть облачным, поэтому для офлайн-экспорта выбирайте локальную папку; само приложение не устанавливает сетевых соединений.

**Сборка:** требуется официальный Android SDK Platform 35, Build Tools 34.0.0, JDK 17, Gradle 8.9 с AGP 8.7.3 (версии подтверждены официальной документацией выше). После установки и принятия условий самим владельцем: `gradle :app:assembleDebug` в папке этого проекта. Либо отдельная GitHub Actions ветка `android-preview` с уже установленными SDK35/Build Tools35.0.0, JDK17 и ручной инструментальной сборкой; workflow подготовлен, но запуск/публикация исключены из этой передачи. APK станет реальным только после сборки и проверки подписи. Проверка на физическом телефоне и очках — отдельно.

### Импорт одного desktop-снимка с ПК

На экране «Снимки с ПК» нажмите «Импорт снимка JSON с ПК» и выберите **один локальный** JSON, экспортированный десктопным KOSTCORE. Просмотр показывает исходный проект/ID, тип, заголовок, весь допустимый текст, версию/дату, относительные логические источники и их состояние; данные неподтверждённые и могут устареть. До 128 КиБ корректного UTF-8 JSON v1, до 16 000 символов тела и 16 источников; ошибочные, дублирующиеся поля, лишняя структура, абсолютные пути, URL в пути, traversal, управляющие/bidi и не переносимые пути отклоняются. Текст и URL внутри тела отображаются как обычный текст, не запускаются.

После просмотра **самостоятельно выберите локальный проект** и подтвердите копирование. Название проекта из файла никогда не означает разрешение на доступ. Снимок хранится отдельно от черновика и обычной очереди, не получает прав, не становится доверенным источником MCP, не отправляется автоматически. До пяти снимков в каждом проекте; повтор той же версии не перезаписывает существующую. Новая версия — отдельная копия. Удаление действует только на локальную копию. Сохраняются старые данные v1 при обновлении до v2, обратная совместимость старого приложения с v2 не предусмотрена. Системный SAF-провайдер может быть облачным, поэтому выбирайте локальный файл.

**Подключение очков:** обычные Ray-Ban Meta не принимают произвольный APK. Companion ставится на телефон; дальнейшая официальная интеграция через Meta DAT, отдельное разрешение устройства, capability per model и явная активная сессия. Android XR работает со своими поддерживаемыми моделями и официальным интерфейсом телефона/гарнитуры. Не собирать фото/аудио в фоне; связь с ПК, локальной памятью и AI — будущий аутентифицированный этап, не открытый порт.

Локальные тесты: 79/79, синтаксис Java, XML и политика разрешений проверены. Установки Android SDK, принятия новых соглашений, работы с Meta-аккаунтом или реальным устройством не было. См. TESTING.md.
