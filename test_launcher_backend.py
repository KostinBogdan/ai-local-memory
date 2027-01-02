"""Synthetic local tests for the desktop launcher boundary."""
import json
import os
from pathlib import Path
import tempfile
import unittest

from store import Store


class LauncherBackendTests(unittest.TestCase):
    def setUp(self):
        self.assertTrue(Path(__file__).with_name('launcher_backend.py').exists(),
                        'desktop backend has not been implemented')
        from launcher_backend import Workspace, LauncherError, make_bundle
        self.Workspace = Workspace
        self.Error = LauncherError
        self.make_bundle = make_bundle
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name).resolve()
        self.home = self.root / 'store'
        self.home.mkdir()
        self.folder = self.root / 'selected'
        self.folder.mkdir()
        (self.folder / 'note.txt').write_text('Synthetic violet sample', encoding='utf-8')

    def test_explicit_dedicated_root_only(self):
        self.assertFalse((self.home / 'Memory').exists())
        bad = self.root / 'unrelated'
        bad.mkdir()
        (bad / 'precious.txt').write_text('leave me alone', encoding='utf-8')
        with self.assertRaises(self.Error):
            self.Workspace.open(bad)
        self.assertFalse((bad / 'Memory').exists())
        missing = self.root / 'not-selected'
        with self.assertRaises(self.Error):
            self.Workspace.open(missing)
        self.assertFalse(missing.exists())
        ws = self.Workspace.open(self.home)
        self.assertEqual(ws.root, self.home)
        self.assertTrue((self.home / 'Memory' / 'memory.sqlite3').exists())

    def test_configured_embeddings_rejected(self):
        Store(self.home)
        (self.home / 'Config' / 'settings.json').write_text(
            json.dumps({'embedding_model': 'synthetic-only'}), encoding='utf-8')
        with self.assertRaises(self.Error) as caught:
            self.Workspace.open(self.home)
        self.assertEqual(caught.exception.code, 'embedding-enabled')

    def test_replaced_data_root_not_used(self):
        ws = self.Workspace.open(self.home)
        self.home.rename(self.root / 'old-store')
        self.home.mkdir()
        with self.assertRaises(self.Error):
            ws.search('demo', 'violet')
        self.assertFalse((self.home / 'Memory').exists())

    def test_explicit_source_sync_fts_and_selected_export(self):
        ws = self.Workspace.open(self.home)
        with self.assertRaises(self.Error):
            ws.sync('demo', 'fixture', self.folder, confirmed=False)
        self.assertEqual(ws.search('demo', 'violet'), [])
        first = ws.sync('demo', 'fixture', self.folder, confirmed=True)
        self.assertEqual(first['indexed'], 1)
        self.assertEqual(ws.sync('demo', 'fixture', self.folder, confirmed=True)['unchanged'], 1)
        hits = ws.search('demo', 'violet')
        self.assertEqual(len(hits), 1)
        self.assertEqual(ws.search('other', 'violet'), [])
        row = ws.read('demo', hits[0]['id'], hits[0]['version'])
        self.assertEqual(row['body'], 'Synthetic violet sample')
        self.assertEqual(row['sources'][0]['relative_path'], 'note.txt')
        self.assertEqual(row['sources'][0]['source_version'], 1)
        bundle = self.make_bundle(row)
        encoded = json.dumps(bundle)
        self.assertNotIn(str(self.home), encoded)
        self.assertNotIn(str(self.folder), encoded)
        target = self.root / 'context.json'
        ws.export(target, bundle)
        self.assertEqual(json.loads(target.read_text(encoding='utf-8')), bundle)
        with self.assertRaises(self.Error):
            ws.export(target, {'different': 'content'})
        self.assertEqual(json.loads(target.read_text(encoding='utf-8')), bundle)
        with self.assertRaises(self.Error):
            ws.export(self.home / 'Config' / 'settings.json', bundle)

    def test_cached_source_status_and_project_notes(self):
        ws = self.Workspace.open(self.home)
        ws.sync('demo', 'fixture', self.folder, confirmed=True)
        Store(self.home).save('demo', 'working', 'Synthetic note', 'Remember amber')
        self.assertEqual(ws.context('demo')[0]['summary'], 'Remember amber')
        self.assertEqual(ws.context('other'), [])
        self.folder.rename(self.root / 'offline')
        self.assertEqual(ws.sync('demo', 'fixture', self.folder, confirmed=True)['status'], 'offline')
        hit = ws.search('demo', 'violet')[0]
        record = ws.read('demo', hit['id'], hit['version'])
        self.assertEqual(record['sources'][0]['status'], 'unavailable')
        self.assertEqual(self.make_bundle(record)['record']['sources'][0]['status'], 'unavailable')
    def test_embedding_config_rejected_before_initializing_database(self):
        conf = self.home/'Config'
        conf.mkdir()
        (conf/'settings.json').write_text(json.dumps({'embedding_model':'fixture'}),encoding='utf-8')
        with self.assertRaises(self.Error) as caught:
            self.Workspace.open(self.home)
        self.assertEqual(caught.exception.code,'embedding-enabled')
        self.assertFalse((self.home/'Memory').exists())

    def test_inherited_environment_root_is_never_used(self):
        from unittest.mock import patch
        inherited = self.root/'inherited'
        inherited.mkdir()
        with patch.dict(os.environ, {'AI_MEMORY_HOME':str(inherited)}):
            ws = self.Workspace.open(self.home)
            ws.sync('demo','fixture',self.folder,confirmed=True)
        self.assertEqual(list(inherited.iterdir()),[])
        self.assertEqual(len(ws.search('demo','violet')),1)

    def test_export_rechecks_source_version_and_status_with_unchanged_record(self):
        ws = self.Workspace.open(self.home)
        other = self.Workspace.open(self.home)
        other.sync('demo', 'fixture', self.folder, confirmed=True)
        hit, = ws.search('demo', 'violet')

        def preview():
            return self.make_bundle(ws.read('demo', hit['id'], hit['version']))

        original = preview()
        # Stripping whitespace leaves the indexed chunk and its ID unchanged.
        (self.folder / 'note.txt').write_text('Synthetic violet sample\n', encoding='utf-8')
        other.sync('demo', 'fixture', self.folder, confirmed=True)
        updated = preview()
        self.assertEqual(updated['record']['sources'][0]['source_version'], 2)
        target = self.root / 'reviewed.json'
        with self.assertRaises(self.Error) as stale:
            ws.export(target, original)
        self.assertEqual(stale.exception.code, 'stale-result')
        self.assertFalse(target.exists())

        self.folder.rename(self.root / 'offline')
        other.sync('demo', 'fixture', self.folder, confirmed=True)
        with self.assertRaises(self.Error) as stale:
            ws.export(target, updated)
        self.assertEqual(stale.exception.code, 'stale-result')
        self.assertFalse(target.exists())
        cached = preview()
        self.assertEqual(cached['record']['sources'][0]['status'], 'unavailable')
        ws.export(target, cached)
        self.assertEqual(json.loads(target.read_bytes()), cached)

    def test_export_rejects_superseded_note_even_if_historical_revision_exists(self):
        ws = self.Workspace.open(self.home)
        db = Store(self.home)
        note = db.save('demo', 'working', 'Plan', 'Draft')
        reviewed = self.make_bundle(ws.read('demo', note['id'], 1))
        db.update('demo', note['id'], 1, 'Plan', 'Final')
        target = self.root / 'note.json'
        with self.assertRaises(self.Error) as stale:
            ws.export(target, reviewed)
        self.assertEqual(stale.exception.code, 'stale-result')
        self.assertFalse(target.exists())
