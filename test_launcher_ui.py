"""Offscreen interaction test; install requirements-desktop.txt first."""
import importlib.util
import json
import os
from pathlib import Path
import tempfile
import time
import unittest
from unittest.mock import patch

HAS_QT = importlib.util.find_spec('PySide6') is not None
if HAS_QT:
    os.environ.setdefault('QT_QPA_PLATFORM', 'offscreen')
    from PySide6.QtCore import Qt
    from PySide6.QtTest import QTest
    from PySide6.QtWidgets import QApplication, QFileDialog


@unittest.skipUnless(HAS_QT, 'install requirements-desktop.txt for GUI tests')
class LauncherUITests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.app = QApplication.instance() or QApplication([])

    def setUp(self):
        self.assertTrue(Path(__file__).with_name('launcher.py').exists(),
                        'desktop launcher has not been implemented')
        from launcher import MainWindow
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name).resolve()
        self.home = self.root / 'store'
        self.home.mkdir()
        self.folder = self.root / 'fixture'
        self.folder.mkdir()
        (self.folder / 'note.txt').write_text('Synthetic violet sample', encoding='utf-8')
        self.win = MainWindow()
        self.win.show()
        self.addCleanup(self.close_window)

    def close_window(self):
        self.wait_idle()
        self.win.close()
        self.app.processEvents()

    def click(self, widget):
        QTest.mouseClick(widget, Qt.MouseButton.LeftButton)
        self.app.processEvents()

    def wait_idle(self, timeout=10):
        deadline = time.monotonic() + timeout
        while self.win.busy and time.monotonic() < deadline:
            QTest.qWait(20)
        self.assertFalse(self.win.busy, 'background task did not finish')
        self.app.processEvents()

    def choose_and_open(self):
        self.assertIsNone(self.win.workspace)
        self.assertFalse(self.win.search_btn.isEnabled())
        with patch.object(QFileDialog, 'getExistingDirectory', return_value=str(self.home)):
            self.click(self.win.choose_store_btn)
        self.assertFalse((self.home / 'Memory').exists())
        self.click(self.win.open_store_btn)
        self.wait_idle()
        self.assertIsNotNone(self.win.workspace)
        self.assertTrue(self.win.search_btn.isEnabled())

    def choose_folder(self):
        with patch.object(QFileDialog, 'getExistingDirectory', return_value=str(self.folder)):
            self.click(self.win.choose_source_btn)
        self.assertFalse(self.win.authorize_check.isChecked())
        self.assertFalse(self.win.sync_btn.isEnabled())

    def index_fixture(self):
        self.choose_and_open()
        self.choose_folder()
        self.click(self.win.authorize_check)
        self.assertTrue(self.win.sync_btn.isEnabled())
        self.win.source_label.setText('fixture')
        self.app.processEvents()
        self.assertFalse(self.win.authorize_check.isChecked())
        self.assertFalse(self.win.sync_btn.isEnabled())
        self.click(self.win.authorize_check)
        QTest.mouseClick(self.win.sync_btn, Qt.MouseButton.LeftButton)
        self.assertTrue(self.win.busy)
        self.assertFalse(self.win.project_edit.isEnabled())
        self.assertFalse(self.win.search_btn.isEnabled())
        self.wait_idle()
        self.assertEqual(self.win.last_sync['indexed'], 1)
        self.assertFalse(self.win.authorize_check.isChecked())

    def view_hit(self):
        self.win.query_edit.setText('violet')
        self.click(self.win.search_btn)
        self.wait_idle()
        self.assertEqual(self.win.results.count(), 1)
        self.win.results.setCurrentRow(0)
        self.click(self.win.preview_btn)
        self.wait_idle()
        self.assertIn('Synthetic violet sample', self.win.preview.toPlainText())
        self.assertIn('note.txt', self.win.preview.toPlainText())
        self.assertTrue(self.win.export_btn.isEnabled())

    def test_real_flow_and_export_then_scope_change(self):
        self.index_fixture()
        self.view_hit()
        target = self.root / 'context.json'
        with patch.object(QFileDialog, 'getSaveFileName', return_value=(str(target), 'JSON')):
            self.click(self.win.export_btn)
        self.wait_idle()
        self.assertEqual(json.loads(target.read_text(encoding='utf-8'))['record']['body'],
                         'Synthetic violet sample')
        self.win.project_edit.setText('other')
        self.app.processEvents()
        self.assertEqual(self.win.results.count(), 0)
        self.assertFalse(self.win.export_btn.isEnabled())
        self.assertNotIn('Synthetic violet sample', self.win.preview.toPlainText())
        self.win.query_edit.setText('violet')
        self.click(self.win.search_btn)
        self.wait_idle()
        self.assertEqual(self.win.results.count(), 0)

    def test_offline_status_and_language_switch(self):
        self.index_fixture()
        self.folder.rename(self.root / 'offline')
        self.click(self.win.authorize_check)
        self.click(self.win.sync_btn)
        self.wait_idle()
        self.assertEqual(self.win.last_sync['status'], 'offline')
        self.view_hit()
        self.assertIn('unavailable', self.win.preview.toPlainText().lower())
        self.win.language.setCurrentIndex(1)
        self.app.processEvents()
        self.assertIn('Поиск', self.win.search_btn.text())
        self.assertIn('note.txt', self.win.preview.toPlainText())

    def test_cancel_store_selection_preserves_current_open_workspace(self):
        self.index_fixture()
        self.view_hit()
        with patch.object(QFileDialog, 'getExistingDirectory', return_value=''):
            self.click(self.win.choose_store_btn)
        self.assertIsNotNone(self.win.workspace)
        self.assertTrue(self.win.export_btn.isEnabled())
        another = self.root / 'new-store'
        another.mkdir()
        with patch.object(QFileDialog, 'getExistingDirectory', return_value=str(another)):
            self.click(self.win.choose_store_btn)
        self.assertIsNone(self.win.workspace)
        self.assertFalse((another / 'Memory').exists())
        self.assertFalse(self.win.export_btn.isEnabled())
    def test_project_context_loads_and_export_only_visible_selected_record(self):
        from store import Store
        self.index_fixture()
        Store(self.home).save('demo','working','Synthetic note','Remember amber')
        self.view_hit()
        self.click(self.win.context_btn)
        self.wait_idle()
        self.assertEqual(self.win.tabs.currentIndex(),1)
        self.assertIn('Remember amber',self.win.notes.toPlainText())
        self.assertFalse(self.win.export_btn.isEnabled())
        self.win.tabs.setCurrentIndex(0)
        self.app.processEvents()
        self.assertTrue(self.win.export_btn.isEnabled())

    def test_busy_close_and_stale_result_never_crosses_project(self):
        import threading
        from launcher_backend import Workspace
        self.index_fixture()
        real_search = Workspace.search
        entered = threading.Event()
        release = threading.Event()
        def delayed(ws,project,query):
            entered.set()
            if not release.wait(5):
                raise RuntimeError('fixture timed out')
            return real_search(ws,project,query)
        self.win.query_edit.setText('violet')
        with patch.object(Workspace,'search',delayed):
            try:
                QTest.mouseClick(self.win.search_btn,Qt.MouseButton.LeftButton)
                self.assertTrue(entered.wait(2))
                self.assertTrue(self.win.busy)
                self.assertFalse(self.win.close())
                self.assertTrue(self.win.isVisible())
                # A non-user/programmatic scope change is also invalidated.
                self.win.project_edit.setText('other')
            finally:
                release.set()
            self.wait_idle()
        self.assertEqual(self.win.results.count(),0)
        self.assertFalse(self.win.export_btn.isEnabled())
        self.assertIn('ignored',self.win.status_label.text())

    def test_question_to_source_and_offline_snapshot(self):
        import subprocess
        import sys
        from test_mcp_profiles import Session

        question = 'Какой код утверждён для этикетки?'
        relative = 'decisions/label.md'
        a, b = 'demo-a', 'demo-b'
        forbidden = 'СЕВЕР-99'
        cli = Path(__file__).with_name('memory_cli.py').resolve()
        self.env = dict(os.environ, AI_MEMORY_HOME=str(self.home), PYTHONUTF8='1')

        def operator(*args):
            return json.loads(subprocess.check_output(
                [sys.executable, '-B', str(cli), *args], env=self.env, timeout=20))

        def write(folder, marker):
            path = folder / relative
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_text('Для этикетки утверждён код ' + marker + '.', encoding='utf-8')

        def call(tool, project, denied=False, **args):
            reply = session.call(tool, project=project, **args)
            self.assertNotIn(forbidden, json.dumps(reply, ensure_ascii=False))
            self.assertEqual(reply.get('isError', False), denied, reply)
            if not denied:
                return json.loads(reply['content'][0]['text'])

        self.choose_and_open()
        other = self.root / 'Demo B'
        write(other, forbidden)
        self.assertEqual(operator('sync-folder', b, 'docs', str(other),
                                  '--confirm-folder-access')['indexed'], 1)
        blocked_id = operator('search', b, question)['hits'][0]['id']
        operator('profile-set', 'reviewer', '--read', a, '--confirm-model-access')
        session = Session(self, 'reviewer')
        self.folder = self.root / 'Demo A'
        write(self.folder, 'ЛАДОГА-17')
        self.win.project_edit.setText(a)
        self.win.source_label.setText('docs')
        self.choose_folder()
        target = self.root / 'snapshot.json'

        def check(version, marker):
            self.click(self.win.authorize_check)
            self.click(self.win.sync_btn)
            self.wait_idle()
            self.assertEqual(self.win.last_sync['indexed'], 1)
            self.assertFalse(self.win.export_btn.isEnabled())
            self.win.query_edit.setText(question)
            self.click(self.win.search_btn)
            self.wait_idle()
            self.assertEqual(self.win.results.count(), 1)
            self.win.results.setCurrentRow(0)
            self.click(self.win.preview_btn)
            self.wait_idle()
            preview = self.win.preview.toPlainText()
            self.assertIn(marker, preview)
            self.assertNotIn(forbidden, preview)
            self.assertIn(relative, preview)
            row = self.win.record
            ref, = row['sources']
            self.assertEqual((ref['relative_path'], ref['source_version'], ref['chunk'],
                              ref['status']), (relative, version, 1, 'indexed'))
            self.assertEqual(ref['source'], '.kostcore/docs/' + relative)
            search = call('memory_search', a, query=question)
            context = call('project_context', a, query=question)
            for hits in (search['hits'], context['related']):
                hit, = hits
                self.assertEqual(hit['id'], row['id'])
                self.assertEqual(hit['sources'], [ref])
            call('memory_search', b, denied=True, query=question)
            call('project_context', b, denied=True, query=question)
            call('memory_read', b, denied=True, id=blocked_id)
            call('memory_read', a, denied=True, id=blocked_id)
            result = call('memory_read', a, id=row['id'])
            self.assertEqual(result['sources'], [ref])
            self.assertEqual(result['body'], row['body'])
            return self.win.results.item(0).text()

        first = check(1, 'ЛАДОГА-17')
        with patch.object(QFileDialog, 'getSaveFileName', return_value=(str(target), 'JSON')):
            self.click(self.win.export_btn)
        self.wait_idle()
        export_status = self.win.status_label.text()
        saved = target.read_bytes()
        bundle = json.loads(saved)
        self.assertEqual(bundle['format'], 'iknow-kostcore-context-v1')
        self.assertIn('snapshot', bundle['notice'].lower())
        self.assertEqual(bundle['record']['project'], a)
        self.assertNotIn(forbidden, saved.decode())
        self.assertNotIn(str(self.root), str(bundle).replace('\\\\', '\\'))
        self.assertEqual(bundle['record']['sources'], self.win.record['sources'])
        self.assertEqual(set(bundle), {'format', 'notice', 'record'})
        write(self.folder, 'ЛАДОГА-18')
        second = check(2, 'ЛАДОГА-18')
        self.assertEqual(target.read_bytes(), saved)
        self.assertEqual(bundle['record']['sources'][0]['source_version'], 1)
        self.assertIn('ЛАДОГА-17', bundle['record']['body'])
        self.assertNotIn('ЛАДОГА-17', self.win.preview.toPlainText())
        self.assertIn('source version 1', first)
        self.assertIn('source version 2', second)
        self.assertIn('snapshot', export_status.lower())
        self.win.language.setCurrentIndex(1)
        self.app.processEvents()
        self.assertIn('версия источника 2', self.win.results.item(0).text().lower())
        self.assertIn('снимок', self.win.export_warning.text().lower())

    def test_external_resync_invalidates_preview_before_export(self):
        from launcher_backend import Workspace

        note = self.folder / 'note.txt'
        note.write_text('ЛАДОГА-17\n' + 'x' * 2520, encoding='utf-8')
        self.win.project_edit.setText('demo-a')
        self.index_fixture()
        self.win.query_edit.setText('ЛАДОГА')
        self.click(self.win.search_btn)
        self.wait_idle()
        self.win.results.setCurrentRow(0)
        self.click(self.win.preview_btn)
        self.wait_idle()
        self.assertIn('ЛАДОГА-17', self.win.preview.toPlainText())
        self.assertTrue(self.win.export_btn.isEnabled())

        other = Workspace.open(self.home)
        note.write_text('ЛАДОГА-18\n' + 'x' * 2520, encoding='utf-8')
        other.sync('demo-a', 'fixture', self.folder, confirmed=True)
        target = self.root / 'cached.json'
        with patch.object(QFileDialog, 'getSaveFileName', return_value=(str(target), 'JSON')):
            self.click(self.win.export_btn)
        self.wait_idle()
        self.assertFalse(target.exists())
        self.assertIsNone(self.win.record)
        self.assertFalse(self.win.export_btn.isEnabled())
        self.assertEqual(self.win.results.count(), 0)
        self.assertNotIn('ЛАДОГА', self.win.preview.toPlainText())
        self.assertIn('Search again', self.win.status_label.text())

        self.click(self.win.search_btn)
        self.wait_idle()
        self.win.results.setCurrentRow(0)
        self.click(self.win.preview_btn)
        self.wait_idle()
        self.assertIn('ЛАДОГА-18', self.win.preview.toPlainText())
        with patch.object(QFileDialog, 'getSaveFileName', return_value=(str(target), 'JSON')):
            self.click(self.win.export_btn)
        self.wait_idle()
        fresh = json.loads(target.read_bytes())['record']
        self.assertIn('ЛАДОГА-18', fresh['body'])
        self.assertEqual(fresh['sources'][0]['source_version'], 2)

    def test_approval_checkbox_remains_clickable_in_wide_source_panel(self):
        self.choose_and_open()
        self.choose_folder()
        self.win.scope_box.setMinimumWidth(950)
        self.app.processEvents()
        self.click(self.win.authorize_check)
        self.assertTrue(self.win.sync_btn.isEnabled())
        self.click(self.win.sync_btn)
        self.wait_idle()
        self.assertFalse(self.win.authorize_check.isChecked())
        self.click(self.win.authorize_check)
        self.assertTrue(self.win.sync_btn.isEnabled())
