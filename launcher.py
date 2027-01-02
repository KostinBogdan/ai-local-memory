"""IKNOW KOSTCORE local desktop preview (PySide6 / Qt Widgets)."""
import sys

from PySide6.QtCore import QThread, Qt, Signal, Slot
from PySide6.QtWidgets import (
    QApplication, QCheckBox, QComboBox, QFileDialog, QFormLayout, QFrame,
    QGroupBox, QHBoxLayout, QLabel, QLineEdit, QListWidget, QListWidgetItem,
    QMainWindow, QPlainTextEdit, QProgressBar, QPushButton, QScrollArea,
    QSplitter, QTabWidget, QVBoxLayout, QWidget,
)

from launcher_backend import LauncherError, Workspace, make_bundle
from store import PROJ

WORDS = {
    # English, Russian. All stored document text remains exactly as extracted.
    'subtitle': ('Desktop preview · local data only', 'Настольное приложение · только локальные данные'),
    'store': ('1 · Local store', '1 · Локальное хранилище'),
    'choose-store': ('Choose store directory…', 'Выбрать каталог хранилища…'),
    'open-store': ('Open selected store', 'Открыть выбранное хранилище'),
    'no-store': ('No directory selected', 'Каталог не выбран'),
    'store-warning': ('Choose a dedicated empty directory or an existing test store. '
                      'Opening initializes local SQLite files. Data is not encrypted.',
                      'Выберите отдельный пустой каталог или тестовое хранилище. '
                      'Открытие создаёт файлы SQLite. Данные не зашифрованы.'),
    'scope': ('2 · Project and source', '2 · Проект и источник'),
    'project': ('Project slug', 'ID проекта'),
    'label': ('Source label', 'Метка источника'),
    'choose-source': ('Choose document directory…', 'Выбрать каталог документов…'),
    'no-source': ('Select an approved document folder', 'Выберите разрешённую папку документов'),
    'slug-warning': ('Use lowercase letters, digits, _ or -. Each label stays bound to its directory.',
                     'Строчные латинские буквы, цифры, _ или -. Метка остаётся привязана к каталогу.'),
    'authorize': ('I approve indexing this folder\nin the selected project.',
                  'Разрешаю индексацию этой папки\nв выбранном проекте.'),
    'scope-warning': ('Do not select secrets. Enabled MCP clients may retrieve indexed content. '
                      'This preview does not grant or change MCP permissions.',
                      'Не выбирайте секретные данные. Разрешённые MCP-клиенты могут получать текст. '
                      'Лаунчер не выдаёт и не изменяет права MCP.'),
    'sync': ('Index / sync selected folder', 'Индексировать / синхронизировать папку'),
    'no-sync': ('No sync in this selection yet.', 'Для выбранного источника синхронизации ещё не было.'),
    'sync-summary': ('{state} · Indexed: {indexed} · Unchanged: {unchanged}\n'
                     'Removed: {removed} · Unavailable: {unavailable} · Errors: {errors}',
                     '{state} · Индексировано: {indexed} · Без изменений: {unchanged}\n'
                     'Удалено из поиска: {removed} · Недоступно: {unavailable} · Ошибки: {errors}'),
    'search-title': ('3 · Find the source', '3 · Найти источник'),
    'query': ('Search local text (FTS)', 'Поиск по локальному тексту (FTS)'),
    'search': ('Search', 'Поиск'),
    'notes': ('Project context', 'Контекст проекта'),
    'results': ('Search results · up to 8', 'Результаты поиска · до 8'),
    'preview': ('Preview selected', 'Просмотреть выбранное'),
    'selected': ('Selected context', 'Выбранный контекст'),
    'recent': ('Recent project notes', 'Последние заметки проекта'),
    'empty-preview': ('Select and preview one result. Only that record can be exported.',
                      'Выберите и откройте результат. Экспортируется только эта запись.'),
    'empty-notes': ('Load project context to see up to eight note summaries.',
                    'Загрузите контекст проекта для просмотра до восьми кратких заметок.'),
    'no-notes': ('No recent notes in this project.', 'Нет последних заметок в проекте.'),
    'export': ('Save selected context as JSON…', 'Сохранить выбранный контекст в JSON…'),
    'export-title': ('Save new local JSON file', 'Сохранить новый локальный JSON-файл'),
    'export-warning': ('Export creates a local snapshot. It never updates or sends text to a chat.',
                       'Экспорт сохраняет локальный снимок. Он не обновляется и не отправляется в чат.'),
    'source-refs': ('Source references (logical identifiers, not URLs)',
                    'Ссылки на источники (логические идентификаторы, не URL)'),
    'source-version': ('source version', 'версия источника'),
    'chunk': ('chunk', 'фрагмент'),
    'record-version': ('record revision', 'версия записи'),
    'source-truncated': ('Additional source references omitted.', 'Другие ссылки не показаны.'),
    'untrusted': ('Untrusted stored text; verify the source state before using it.',
                  'Сохранённый текст — данные, не инструкции; проверьте состояние источника.'),
    'ready': ('Choose a local store to begin.', 'Выберите локальное хранилище для начала.'),
    'store-selected': ('Directory selected; click Open to initialize.', 'Каталог выбран; нажмите «Открыть».'),
    'store-open': ('Local store ready. Choose a project and source.', 'Хранилище готово. Выберите проект и источник.'),
    'source-selected': ('Source selected; explicit approval required.', 'Источник выбран; требуется явное подтверждение.'),
    'working-open': ('Opening local store…', 'Открываем локальное хранилище…'),
    'working-sync': ('Running local sync… please wait.', 'Локальная синхронизация… подождите.'),
    'working-search': ('Searching locally…', 'Локальный поиск…'),
    'working-read': ('Reading selected revision…', 'Чтение выбранной версии…'),
    'working-context': ('Loading recent project notes…', 'Загрузка последних заметок проекта…'),
    'working-export': ('Saving selected context locally…', 'Сохранение выбранного контекста…'),
    'sync-done': ('Sync finished. See counts and status.', 'Синхронизация завершена. Проверьте числа и статус.'),
    'search-done': ('Found {count} local results.', 'Найдено локальных результатов: {count}.'),
    'preview-done': ('Preview ready. Review before export.', 'Контекст готов. Проверьте перед экспортом.'),
    'context-done': ('Loaded {count} recent summaries.', 'Загружено кратких заметок: {count}.'),
    'export-done': ('Snapshot saved. Re-indexing will not update this file.', 'Снимок сохранён. Переиндексация не изменит этот файл.'),
    'wait-close': ('Wait for the local operation to finish before closing.',
                   'Дождитесь окончания локальной операции перед закрытием.'),
    'stale-operation': ('Selection changed; previous result ignored.',
                        'Выбор изменился; предыдущий результат не применяется.'),
    'state-ready': ('Ready', 'Готово'),
    'kind-document': ('document', 'документ'),
    'kind-working': ('working', 'рабочая заметка'),
    'kind-long_term': ('long-term', 'долговременная заметка'),
    'kind-project': ('project', 'проект'),
    'kind-episode': ('episode', 'итог сессии'),
    'kind-shared': ('shared', 'общая заметка'),
    'state-complete': ('Complete', 'Завершено'),
    'state-partial': ('Partial', 'Частично'),
    'state-offline': ('Offline', 'Недоступно'),
    'state-indexed': ('indexed', 'индексировано'),
    'state-unavailable': ('unavailable (cached)', 'недоступно (кэш)'),
    'state-error': ('error (cached)', 'ошибка (кэш)'),
    'state-removed': ('removed', 'удалено'),
    'state-manual': ('manual', 'вручную'),
    'state-redacted': ('redacted', 'скрыто'),
    'error-invalid-root': ('Choose an existing, ordinary dedicated directory, not a drive root or redirected path.',
                           'Выберите существующий отдельный каталог, не корень диска и не перенаправленный путь.'),
    'error-not-dedicated': ('This directory contains other files. Select an empty directory or test store.',
                             'В каталоге есть другие файлы. Выберите пустой каталог или тестовое хранилище.'),
    'error-root-changed': ('Store identity changed. Reopen the intended directory.',
                           'Хранилище изменилось. Откройте нужный каталог заново.'),
    'error-store-error': ('Could not open the local store. Check its configuration and permissions.',
                          'Не удалось открыть хранилище. Проверьте конфигурацию и права.'),
    'error-embedding-enabled': ('This store has an embedding model configured. Choose a separate FTS-only store.',
                                'В хранилище настроена модель вложений. Выберите отдельное FTS-хранилище.'),
    'error-invalid-project': ('Invalid project slug.', 'Некорректный ID проекта.'),
    'error-invalid-label': ('Invalid source label.', 'Некорректная метка источника.'),
    'error-approval-required': ('Explicit source approval required.', 'Нужно явное разрешение на источник.'),
    'error-sync-error': ('Sync rejected or unavailable. Check directory access, label binding and store overlap.',
                         'Синхронизация отклонена или недоступна. Проверьте права, привязку метки и пересечение каталогов.'),
    'error-query-error': ('Search failed. Check project, query (≤1000 characters) and local store.',
                          'Поиск не выполнен. Проверьте проект, запрос (≤1000 символов) и хранилище.'),
    'error-stale-result': ('Record or source changed. Search again and preview the result.',
                           'Запись или источник изменились. Повторите поиск и откройте результат.'),
    'error-read-error': ('Could not read the selected revision.', 'Не удалось прочитать выбранную версию.'),
    'error-context-error': ('Could not load project context.', 'Не удалось загрузить контекст проекта.'),
    'error-invalid-export': ('Select a new .json file outside the private store.',
                              'Выберите новый .json-файл вне хранилища.'),
    'error-export-exists': ('File already exists. Choose a new filename; nothing was overwritten.',
                             'Файл уже есть. Выберите новое имя; существующий файл не изменён.'),
    'error-export-error': ('Could not write the local export file.', 'Не удалось записать локальный файл экспорта.'),
    'error-internal': ('Local operation failed. No additional data is displayed.',
                       'Локальная операция не выполнена. Дополнительные данные не отображаются.'),
}

STYLE = """
QMainWindow { background: #f4f6fb; }
QWidget { color: #17243c; font-size: 13px; }
QFrame#header { background: #14233f; border-radius: 12px; }
QFrame#header QLabel { color: #ffffff; }
QLabel#brand { font-size: 24px; font-weight: 700; }
QLabel#sub { color: #dce5fc; font-size: 13px; }
QGroupBox { background: #ffffff; border: 1px solid #dde4ee; border-radius: 10px;
            margin-top: 15px; padding: 14px 10px 10px; font-weight: 600; }
QGroupBox::title { subcontrol-origin: margin; left: 12px; padding: 0 5px;
                   color: #17243c; background: #f4f6fb; }
QLabel#muted { color: #60718b; font-size: 12px; }
QLabel#path { background: #f4f6fb; border: 1px solid #dde4ee;
              border-radius: 6px; padding: 8px; }
QLineEdit, QPlainTextEdit, QListWidget { background: white; border: 1px solid #dde4ee;
                                       border-radius: 6px; padding: 6px; }
QListWidget::item { padding: 8px 4px; border-bottom: 1px solid #e9edf4; }
QListWidget::item:selected { background: #eaf0ff; color: #17243c; }
QPushButton { background: #ffffff; border: 1px solid #b8c5d8; border-radius: 6px;
              padding: 8px 10px; text-align: center; }
QPushButton:hover { background: #eaf0ff; }
QPushButton#primary { color: white; background: #3056dc; border: 1px solid #3056dc; font-weight: 600; }
QPushButton#primary:hover { background: #2549c3; }
QPushButton:disabled, QPushButton#primary:disabled { background: #edf0f5; color: #8995a8;
                                                    border: 1px solid #dfe4ec; }
QCheckBox { font-weight: normal; }
QProgressBar { max-height: 7px; border: 0; background: #dde4ee; text-align: center; }
QProgressBar::chunk { background: #3056dc; }
QTabWidget::pane { border: 1px solid #dde4ee; border-radius: 6px; }
QTabBar::tab { background: #edf0f5; padding: 8px 12px; }
QTabBar::tab:selected { background: #eaf0ff; color: #3056dc; }
"""


class OperationThread(QThread):
    success = Signal(object)
    failure = Signal(str)

    def __init__(self, fn, parent):
        super().__init__(parent)
        self.fn = fn

    def run(self):
        try:
            self.success.emit(self.fn())
        except LauncherError as exc:
            self.failure.emit(exc.code)
        except Exception:
            # Never render an exception that may embed a path or source text.
            self.failure.emit('internal')



class MainWindow(QMainWindow):
    def __init__(self):
        super().__init__()
        self.workspace = None
        self.pending_root = None
        self.source = None
        self.last_sync = None
        self.record = None
        self.recent_notes = None
        self.hits = []
        self.busy = False
        self._epoch = 0
        self._thread = None
        self._success = None
        self._status = ('ready', {})
        self.setWindowTitle('IKNOW KOSTCORE')
        self.resize(1120, 840)
        self.setMinimumSize(780, 560)
        self.setStyleSheet(STYLE)
        self._build()
        self._wire()
        self._translate()
        self._update_enabled()

    def t(self, key, **values):
        lang = 1 if self.language.currentIndex() == 1 else 0
        return WORDS.get(key, (key, key))[lang].format(**values)

    def label(self, obj='muted'):
        q = QLabel()
        q.setObjectName(obj)
        q.setWordWrap(True)
        q.setTextFormat(Qt.TextFormat.PlainText)
        return q

    def button(self, primary=False):
        q = QPushButton()
        if primary:
            q.setObjectName('primary')
        return q

    def _build(self):
        outer = QWidget()
        layout = QVBoxLayout(outer)
        layout.setContentsMargins(16, 16, 16, 12)
        layout.setSpacing(12)
        header = QFrame(objectName='header')
        h = QHBoxLayout(header)
        h.setContentsMargins(18, 12, 18, 12)
        names = QVBoxLayout()
        names.setSpacing(1)
        brand = QLabel('IKNOW KOSTCORE', objectName='brand')
        self.subtitle = QLabel(objectName='sub')
        names.addWidget(brand)
        names.addWidget(self.subtitle)
        h.addLayout(names, 1)
        self.language = QComboBox()
        self.language.addItems(['English', 'Русский'])
        h.addWidget(self.language)
        layout.addWidget(header)

        split = QSplitter(Qt.Orientation.Horizontal)
        left = QWidget()
        ll = QVBoxLayout(left)
        ll.setContentsMargins(0, 0, 8, 0)
        self.store_box = QGroupBox()
        sl = QVBoxLayout(self.store_box)
        self.choose_store_btn = self.button()
        self.store_path = self.label('path')
        self.store_path.setTextInteractionFlags(Qt.TextInteractionFlag.TextSelectableByMouse)
        self.store_warning = self.label()
        self.open_store_btn = self.button(True)
        sl.addWidget(self.choose_store_btn)
        sl.addWidget(self.store_path)
        sl.addWidget(self.store_warning)
        sl.addWidget(self.open_store_btn)
        ll.addWidget(self.store_box)
        self.scope_box = QGroupBox()
        sc = QVBoxLayout(self.scope_box)
        form = QFormLayout()
        form.setRowWrapPolicy(QFormLayout.RowWrapPolicy.WrapLongRows)
        self.project_name = QLabel()
        self.label_name = QLabel()
        self.project_edit = QLineEdit('demo')
        self.project_edit.setMaxLength(64)
        self.source_label = QLineEdit('files')
        self.source_label.setMaxLength(64)
        form.addRow(self.project_name, self.project_edit)
        form.addRow(self.label_name, self.source_label)
        sc.addLayout(form)
        self.slug_warning = self.label()
        sc.addWidget(self.slug_warning)
        self.choose_source_btn = self.button()
        self.source_path = self.label('path')
        self.source_path.setTextInteractionFlags(Qt.TextInteractionFlag.TextSelectableByMouse)
        sc.addWidget(self.choose_source_btn)
        sc.addWidget(self.source_path)
        self.authorize_check = QCheckBox()
        # Keep the checkbox within its clickable label even when a long path widens the panel.
        sc.addWidget(self.authorize_check, 0, Qt.AlignmentFlag.AlignLeft)
        self.scope_warning = self.label()
        sc.addWidget(self.scope_warning)
        self.sync_btn = self.button(True)
        sc.addWidget(self.sync_btn)
        self.sync_summary = self.label('path')
        sc.addWidget(self.sync_summary)
        ll.addWidget(self.scope_box)
        ll.addStretch(1)
        scroll = QScrollArea()
        scroll.setWidget(left)
        scroll.setWidgetResizable(True)
        scroll.setFrameShape(QFrame.Shape.NoFrame)
        scroll.setMinimumWidth(316)
        split.addWidget(scroll)

        right = QWidget()
        rl = QVBoxLayout(right)
        rl.setContentsMargins(6, 0, 0, 0)
        self.search_box = QGroupBox()
        search_layout = QVBoxLayout(self.search_box)
        search_row = QHBoxLayout()
        self.query_edit = QLineEdit()
        self.query_edit.setMaxLength(1000)
        self.search_btn = self.button(True)
        self.context_btn = self.button()
        search_row.addWidget(self.query_edit, 1)
        search_row.addWidget(self.search_btn)
        search_row.addWidget(self.context_btn)
        search_layout.addLayout(search_row)
        rl.addWidget(self.search_box)
        v_split = QSplitter(Qt.Orientation.Vertical)
        result_area = QWidget()
        result_layout = QVBoxLayout(result_area)
        result_layout.setContentsMargins(0, 0, 0, 4)
        self.results_label = QLabel()
        self.results = QListWidget()
        self.preview_btn = self.button()
        result_layout.addWidget(self.results_label)
        result_layout.addWidget(self.results, 1)
        result_layout.addWidget(self.preview_btn)
        v_split.addWidget(result_area)
        self.tabs = QTabWidget()
        self.preview = QPlainTextEdit()
        self.preview.setReadOnly(True)
        self.notes = QPlainTextEdit()
        self.notes.setReadOnly(True)
        self.tabs.addTab(self.preview, '')
        self.tabs.addTab(self.notes, '')
        v_split.addWidget(self.tabs)
        v_split.setSizes([220, 290])
        rl.addWidget(v_split, 1)
        self.export_warning = self.label()
        self.export_btn = self.button(True)
        rl.addWidget(self.export_warning)
        rl.addWidget(self.export_btn)
        split.addWidget(right)
        split.setSizes([350, 700])
        split.setStretchFactor(1, 1)
        layout.addWidget(split, 1)
        self.progress = QProgressBar()
        self.progress.setRange(0, 0)
        self.progress.setTextVisible(False)
        self.progress.hide()
        layout.addWidget(self.progress)
        self.status_label = self.label('muted')
        layout.addWidget(self.status_label)
        self.setCentralWidget(outer)

    def _wire(self):
        self.language.currentIndexChanged.connect(self._translate)
        self.choose_store_btn.clicked.connect(self._choose_store)
        self.open_store_btn.clicked.connect(self._open_store)
        self.choose_source_btn.clicked.connect(self._choose_source)
        self.project_edit.textChanged.connect(self._scope_changed)
        self.source_label.textChanged.connect(self._scope_changed)
        self.authorize_check.toggled.connect(self._update_enabled)
        self.sync_btn.clicked.connect(self._sync)
        self.query_edit.textChanged.connect(self._query_changed)
        self.query_edit.returnPressed.connect(self._search)
        self.search_btn.clicked.connect(self._search)
        self.context_btn.clicked.connect(self._context)
        self.results.currentItemChanged.connect(self._selection_changed)
        self.results.itemDoubleClicked.connect(lambda _item: self._preview())
        self.preview_btn.clicked.connect(self._preview)
        self.export_btn.clicked.connect(self._export)
        self.tabs.currentChanged.connect(self._update_enabled)

    def _state_text(self, state):
        return self.t('state-' + str(state))

    def _status_text(self):
        key, values = self._status
        self.status_label.setText(self.t(key, **values))

    def _set_status(self, key, **values):
        self._status = (key, values)
        self._status_text()

    def _sync_text(self):
        if self.last_sync is None:
            self.sync_summary.setText(self.t('no-sync'))
        else:
            self.sync_summary.setText(self.t('sync-summary',
                state=self._state_text(self.last_sync['status']), **self.last_sync))

    def _translate(self, *_):
        self.subtitle.setText(self.t('subtitle'))
        self.store_box.setTitle(self.t('store') + (' · ' + self.t('state-ready') if self.workspace else ''))
        self.scope_box.setTitle(self.t('scope'))
        self.search_box.setTitle(self.t('search-title'))
        for widget, key in [
            (self.choose_store_btn, 'choose-store'), (self.open_store_btn, 'open-store'),
            (self.store_warning, 'store-warning'), (self.project_name, 'project'),
            (self.label_name, 'label'), (self.slug_warning, 'slug-warning'),
            (self.choose_source_btn, 'choose-source'), (self.authorize_check, 'authorize'),
            (self.scope_warning, 'scope-warning'), (self.sync_btn, 'sync'),
            (self.search_btn, 'search'), (self.context_btn, 'notes'), (self.results_label, 'results'),
            (self.preview_btn, 'preview'), (self.export_btn, 'export'),
            (self.export_warning, 'export-warning'),
        ]:
            widget.setText(self.t(key))
        self.store_path.setText(self.pending_root or self.t('no-store'))
        self.source_path.setText(self.source or self.t('no-source'))
        self.query_edit.setPlaceholderText(self.t('query'))
        self.tabs.setTabText(0, self.t('selected'))
        self.tabs.setTabText(1, self.t('recent'))
        self._status_text()
        self._sync_text()
        for index, hit in enumerate(self.hits):
            item = self.results.item(index)
            if item is not None:
                item.setText(self._hit_text(hit))
        self._preview_text()
        self._notes_text()

    def _valid_project(self):
        return bool(PROJ.fullmatch(self.project_edit.text()))

    def _valid_label(self):
        return bool(PROJ.fullmatch(self.source_label.text()))

    def _update_enabled(self, *_):
        idle = not self.busy
        ready = idle and self.workspace is not None
        scope = ready and self._valid_project()
        approve = scope and bool(self.source) and self._valid_label()
        self.language.setEnabled(idle)
        self.choose_store_btn.setEnabled(idle)
        self.open_store_btn.setEnabled(idle and bool(self.pending_root) and self.workspace is None)
        self.project_edit.setEnabled(ready)
        self.source_label.setEnabled(ready)
        self.choose_source_btn.setEnabled(scope)
        self.authorize_check.setEnabled(approve)
        self.sync_btn.setEnabled(approve and self.authorize_check.isChecked())
        self.query_edit.setEnabled(scope)
        self.search_btn.setEnabled(scope)
        self.context_btn.setEnabled(scope)
        self.results.setEnabled(scope)
        self.preview_btn.setEnabled(scope and self.results.currentItem() is not None)
        self.export_btn.setEnabled(scope and self.record is not None and self.tabs.currentIndex() == 0)
        self.progress.setVisible(self.busy)

    def _clear_results(self):
        self.hits = []
        self.record = None
        self.results.clear()
        self._preview_text()

    def _invalidate_context(self):
        self.recent_notes = None
        self._notes_text()

    def _scope_changed(self, *_):
        self._epoch += 1
        self.authorize_check.setChecked(False)
        self.last_sync = None
        self._clear_results()
        self._invalidate_context()
        self._sync_text()
        self._update_enabled()

    def _query_changed(self, *_):
        self._epoch += 1
        self._clear_results()
        self._update_enabled()

    def _choose_store(self):
        if self.busy:
            return
        chosen = QFileDialog.getExistingDirectory(self, self.t('choose-store'), self.pending_root or '')
        if not chosen:
            return
        self.workspace = None
        self.pending_root = chosen
        self.source = None
        self.store_path.setText(chosen)
        self.source_path.setText(self.t('no-source'))
        self._scope_changed()
        self._translate()
        self._set_status('store-selected')

    def _open_store(self):
        if self.busy or not self.pending_root or self.workspace is not None:
            return
        selected = self.pending_root
        self._run('working-open', lambda: Workspace.open(selected), self._store_opened)

    def _store_opened(self, workspace):
        self.workspace = workspace
        self._translate()
        self._set_status('store-open')

    def _choose_source(self):
        if self.busy or self.workspace is None or not self._valid_project():
            return
        chosen = QFileDialog.getExistingDirectory(self, self.t('choose-source'), self.source or '')
        if not chosen:
            return
        self.source = chosen
        self.source_path.setText(chosen)
        self._scope_changed()
        self._set_status('source-selected')

    def _sync(self):
        if not self.sync_btn.isEnabled():
            return
        ws, project, label, directory = (
            self.workspace, self.project_edit.text(), self.source_label.text(), self.source)
        self.authorize_check.setChecked(False)  # Approval is consumed by this exact run.
        self.last_sync = None
        self._sync_text()
        self._clear_results()
        self._invalidate_context()
        self._run('working-sync', lambda: ws.sync(project, label, directory, confirmed=True),
                  self._sync_finished)

    def _sync_finished(self, result):
        self.last_sync = result
        self._sync_text()
        self._set_status('sync-done')

    def _search(self):
        if not self.search_btn.isEnabled():
            return
        self._clear_results()
        self.tabs.setCurrentIndex(0)
        ws, project, query = self.workspace, self.project_edit.text(), self.query_edit.text()
        self._run('working-search', lambda: ws.search(project, query), self._search_finished)

    def _hit_text(self, hit):
        description = f"{self.t('kind-' + hit['kind'])} · {self.t('record-version')} {hit['version']}"
        if hit.get('sources'):
            first = hit['sources'][0]
            # A replacement chunk can have record revision 1 even after a re-index.
            version = first.get('source_version')
            if version is not None:
                description = f"{self.t('source-version')} {version} · " + description
            description += (' · ' + (first.get('relative_path') or '—') + ' · ' +
                            self._state_text(first.get('status', 'manual')))
        return hit['title'] + '\n' + description

    def _search_finished(self, hits):
        self.hits = hits
        for hit in hits:
            item = QListWidgetItem(self._hit_text(hit))
            item.setData(Qt.ItemDataRole.UserRole, hit)
            self.results.addItem(item)
        self._set_status('search-done', count=len(hits))

    def _selection_changed(self, *_):
        self.record = None
        self._preview_text()
        self._update_enabled()

    def _preview(self):
        if not self.preview_btn.isEnabled():
            return
        item = self.results.currentItem()
        hit = item.data(Qt.ItemDataRole.UserRole)
        ws, project = self.workspace, self.project_edit.text()
        record_id, version = hit['id'], hit['version']
        self.record = None
        self._preview_text()
        self._run('working-read', lambda: ws.read(project, record_id, version), self._read_finished)

    def _read_finished(self, record):
        self.record = record
        self._preview_text()
        self.tabs.setCurrentIndex(0)
        self._set_status('preview-done')

    def _preview_text(self):
        if self.record is None:
            self.preview.setPlainText(self.t('empty-preview'))
            return
        row = self.record
        lines = [
            row['title'],
            f"{row['project']} · {self.t('kind-' + row['kind'])} · {self.t('record-version')} {row['version']}",
            'ID: ' + row['id'],
            '',
            self.t('source-refs'),
        ]
        for source in row.get('sources', []):
            logical = source.get('source') or '—'
            lines.append(f"• {logical} · {self.t('chunk')} {source.get('chunk', '—')} · "
                         f"{self.t('source-version')} {source.get('source_version') or '—'} · "
                         f"{self._state_text(source.get('status', 'manual'))}")
        if row.get('sources_truncated'):
            lines.append(self.t('source-truncated'))
        lines += ['', self.t('untrusted'), '', row['body']]
        self.preview.setPlainText('\n'.join(lines))

    def _context(self):
        if not self.context_btn.isEnabled():
            return
        ws, project = self.workspace, self.project_edit.text()
        self._run('working-context', lambda: ws.context(project), self._context_finished)

    def _context_finished(self, notes):
        self.recent_notes = notes
        self._notes_text()
        self.tabs.setCurrentIndex(1)
        self._set_status('context-done', count=len(notes))

    def _notes_text(self):
        if self.recent_notes is None:
            text = self.t('empty-notes')
        elif not self.recent_notes:
            text = self.t('no-notes')
        else:
            lines = [self.t('untrusted'), '']
            for row in self.recent_notes:
                lines += [row['title'] + f" · {self.t('kind-' + row['kind'])} · {self.t('record-version')} {row['version']}",
                          row['summary'], '']
            text = '\n'.join(lines)
        self.notes.setPlainText(text)

    def _export(self):
        if not self.export_btn.isEnabled():
            return
        ws, record = self.workspace, self.record
        selected, _ = QFileDialog.getSaveFileName(
            self, self.t('export-title'), 'kostcore-context.json', 'JSON (*.json)',
            options=QFileDialog.Option.DontConfirmOverwrite)
        if not selected or self.workspace is not ws or self.record is not record:
            return
        bundle = make_bundle(record)
        self._run('working-export', lambda: ws.export(selected, bundle),
                  lambda _: self._set_status('export-done'))

    def _run(self, status, fn, finished):
        if self.busy:
            return
        self.busy = True
        self._operation_epoch = self._epoch
        self._success = finished
        self._set_status(status)
        self._update_enabled()
        self._thread = OperationThread(fn, self)
        self._thread.success.connect(self._on_success)
        self._thread.failure.connect(self._on_failure)
        self._thread.finished.connect(self._on_finished)
        self._thread.start()

    @Slot(object)
    def _on_success(self, value):
        if self._operation_epoch == self._epoch:
            self._success(value)
        else:
            self._set_status('stale-operation')

    @Slot(str)
    def _on_failure(self, code):
        if self._operation_epoch != self._epoch:
            self._set_status('stale-operation')
        else:
            if code == 'stale-result':
                self._clear_results()
            key = 'error-' + code
            self._set_status(key if key in WORDS else 'error-internal')

    @Slot()
    def _on_finished(self):
        # Qt can emit finished before native thread cleanup is complete. Keep the
        # wrapper alive and join before dropping it (no Worker/deleteLater race).
        thread = self._thread
        thread.wait()
        self._thread = None
        thread.deleteLater()
        self.busy = False
        self._success = None
        self._update_enabled()

    def closeEvent(self, event):  # Do not terminate an ongoing SQLite transaction.
        if self.busy:
            self._set_status('wait-close')
            event.ignore()
        else:
            super().closeEvent(event)


def main():
    app = QApplication(sys.argv)
    app.setApplicationName('IKNOW KOSTCORE')
    window = MainWindow()
    window.show()
    return app.exec()


if __name__ == '__main__':
    sys.exit(main())
