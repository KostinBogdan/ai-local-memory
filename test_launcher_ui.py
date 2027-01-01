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
