import os
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest
from store import Store

HERE = Path(__file__).parent

class FolderSyncTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        # macOS TEMP may have a /var or /tmp symlink ancestor. Only resolve
        # the test-owned temporary root, before selecting synthetic folders.
        self.root = Path(tmp.name).resolve()
        self.folder = self.root / 'selected'
        self.folder.mkdir()
        self.home = self.root / 'store'
        self.store = Store(self.home)
    def cli(self, *args, check=True):
        proc = subprocess.run([sys.executable, '-B', str(HERE / 'memory_cli.py'),
                               '--home', str(self.home), *args], capture_output=True,
                              text=True, timeout=30)
        if check:
            self.assertEqual(proc.returncode, 0, proc.stderr)
            return json.loads(proc.stdout)
        return proc
    def sync(self, path=None, project='demo', label='fixture'):
        return self.cli('sync-folder', project, label, str(path or self.folder),
                        '--confirm-folder-access')
    def file(self, name, text):
        p = self.folder / name
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_text(text, encoding='utf-8')
        return p
    def hits(self, word, project='demo'):
        return self.store.search(project, word, semantic=False)['hits']
    def test_explicit_folder_and_supported_files(self):
        self.file('a.txt', 'violet sample unicorn')
        self.file('nested/b.md', 'amber sample')
        self.file('.hidden.txt', 'secretfixture')
        self.file('skip.exe', 'badfixture')
        self.assertNotEqual(self.cli('sync-folder', 'demo', 'fixture', str(self.folder),
                                     check=False).returncode, 0)
        self.assertEqual(self.sync()['indexed'], 2)
        self.assertEqual(len(self.hits('unicorn')), 1)
        self.assertEqual(len(self.hits('amber')), 1)
        self.assertEqual(self.hits('secretfixture'), [])
        self.assertEqual(self.hits('badfixture'), [])
    def test_changed_only_with_identical_size_mtime(self):
        p = self.file('a.txt', 'violet sample')
        self.sync()
        hit = self.hits('violet')[0]
        self.assertEqual(self.sync()['unchanged'], 1)
        old = p.stat()
        p.write_text('orange sample', encoding='utf-8')
        os.utime(p, ns=(old.st_atime_ns, old.st_mtime_ns))
        self.assertEqual(self.sync()['indexed'], 1)
        self.assertEqual(self.hits('violet'), [])
        new = self.hits('orange')[0]
        self.assertNotEqual(hit['id'], new['id'])
        self.assertEqual(new['sources'][0]['source_version'], 2)
        self.assertEqual(new['sources'][0]['relative_path'], 'a.txt')
        self.assertEqual(self.store.read('demo', new['id'])['body'], 'orange sample')
    def test_offline_not_removal_and_removed_hides_result(self):
        p = self.file('a.txt', 'violet sample')
        self.sync()
        unavailable = self.root / 'temporarily-away'
        self.folder.rename(unavailable)
        self.assertEqual(self.sync()['status'], 'offline')
        self.assertEqual(self.hits('violet')[0]['sources'][0]['status'], 'unavailable')
        unavailable.rename(self.folder)
        self.assertEqual(self.sync()['unchanged'], 1)
        self.assertEqual(self.hits('violet')[0]['sources'][0]['status'], 'indexed')
        p.unlink()
        self.assertEqual(self.sync()['removed'], 1)
        self.assertEqual(self.hits('violet'), [])
    def test_symlink_never_indexes_and_old_cache_marked_stale(self):
        p = self.file('a.txt', 'violet sample')
        outside = self.root / 'outside.txt'
        outside.write_text('alienfile', encoding='utf-8')
        self.sync()
        p.unlink()
        try:
            p.symlink_to(outside)
        except (OSError, NotImplementedError):
            self.skipTest('symlinks unavailable')
        self.sync()
        self.assertEqual(self.hits('alienfile'), [])
        self.assertEqual(self.hits('violet')[0]['sources'][0]['status'], 'unavailable')
    def test_selected_folder_with_redirected_ancestor_still_rejected(self):
        self.file('a.txt', 'violet sample')
        alias = self.root / 'redirected-parent'
        try:
            alias.symlink_to(self.root, target_is_directory=True)
        except (OSError, NotImplementedError):
            self.skipTest('directory symlinks unavailable')
        result = self.cli('sync-folder', 'demo', 'fixture',
                          str(alias / 'selected'), '--confirm-folder-access', check=False)
        self.assertNotEqual(result.returncode, 0)
        self.assertIn('choose an existing, non-redirected directory', result.stderr)
        self.assertEqual(self.hits('violet'), [])
        self.assertEqual(self.sync()['indexed'], 1)
    def test_duplicate_sources_and_project_isolation(self):
        self.file('a.txt', 'violet sample')
        self.file('b.txt', 'violet sample')
        self.sync()
        hit = self.hits('violet')[0]
        self.assertEqual({s['relative_path'] for s in hit['sources']}, {'a.txt', 'b.txt'})
        self.assertEqual(self.hits('violet', 'other'), [])
        (self.folder / 'a.txt').unlink()
        self.sync()
        self.assertEqual([s['relative_path'] for s in self.hits('violet')[0]['sources']], ['b.txt'])
    def test_reject_rebinding_and_store_overlap(self):
        self.file('a.txt','violet sample')
        self.sync()
        another = self.root / 'another'
        another.mkdir()
        result = self.cli('sync-folder', 'demo', 'fixture', str(another), '--confirm-folder-access', check=False)
        self.assertNotEqual(result.returncode, 0)
        self.assertNotEqual(self.cli('sync-folder', 'demo', 'secret', str(self.home), '--confirm-folder-access', check=False).returncode, 0)
    def test_extraction_error_retains_previous_cache(self):
        p = self.file('a.txt', 'violet sample')
        self.sync()
        p.write_text('password=fake-test-value', encoding='utf-8')
        self.assertEqual(self.sync()['errors'], 1)
        self.assertEqual(self.hits('fake-test-value'), [])
        self.assertEqual(self.hits('violet')[0]['sources'][0]['status'], 'error')
    def test_hardlink_rejected_and_cached_reference_unavailable(self):
        p = self.file('a.txt', 'violet sample')
        outside = self.root / 'outside.txt'
        outside.write_text('alienfile', encoding='utf-8')
        self.sync()
        p.unlink()
        try:
            os.link(outside, p)
        except (OSError, NotImplementedError):
            self.skipTest('hardlinks unavailable')
        self.assertEqual(self.sync()['unavailable'], 1)
        self.assertEqual(self.hits('alienfile'), [])
        self.assertEqual(self.hits('violet')[0]['sources'][0]['status'], 'unavailable')
    def test_replaced_directory_is_offline_not_empty(self):
        self.file('a.txt', 'violet sample')
        self.sync()
        self.folder.rename(self.root / 'old-folder')
        self.folder.mkdir()
        self.file('different.txt', 'alienfile')
        self.assertEqual(self.sync()['status'], 'offline')
        self.assertEqual(self.hits('alienfile'), [])
        self.assertEqual(self.hits('violet')[0]['sources'][0]['status'], 'unavailable')
    def test_mcp_returns_relative_reference_and_fragment_only(self):
        self.file('sub/source.md', 'violet sample')
        self.sync()
        self.cli('allow-mcp','demo','--confirm-model-access')
        hit=self.hits('violet')[0]
        requests=[
            dict(id=0,method='initialize',params=dict(protocolVersion='2025-11-25',
               capabilities={},clientInfo=dict(name='fixture',version='1'))),
            dict(method='notifications/initialized'),
            dict(id=1,method='tools/call',params=dict(name='memory_search',
                 arguments=dict(project='demo',query='violet',semantic=False))),
            dict(id=2,method='tools/call',params=dict(name='memory_read',
                 arguments=dict(project='demo',id=hit['id']))),
            dict(id=3,method='tools/call',params=dict(name='memory_read',
                 arguments=dict(project='other',id=hit['id']))),
        ]
        data=''.join(json.dumps(dict(jsonrpc='2.0',**r))+'\n' for r in requests)
        proc=subprocess.run([sys.executable,'-B',str(HERE/'server.py')],
            input=data,text=True,env=dict(os.environ,AI_MEMORY_HOME=str(self.home)),
            capture_output=True,timeout=30,check=True)
        self.assertEqual(proc.stderr,'')
        replies={r['id']:r for r in map(json.loads,proc.stdout.splitlines())}
        result=json.loads(replies[1]['result']['content'][0]['text'])
        self.assertEqual(result['hits'][0]['sources'][0]['relative_path'],'sub/source.md')
        self.assertNotIn('body',result['hits'][0])
        record=json.loads(replies[2]['result']['content'][0]['text'])
        self.assertEqual(record['body'],'violet sample')
        self.assertTrue(replies[3]['result']['isError'])
        self.assertNotIn(str(self.folder),proc.stdout)
    def test_installer_includes_folder_sync_module(self):
        self.assertIn("'folder_sync.py'", (HERE/'Install.ps1').read_text(encoding='utf-8'))
    def test_credential_like_relative_path_not_exposed(self):
        self.file('password=fake-test-value/source.txt','violet sample')
        self.assertEqual(self.sync()['errors'],1)
        self.assertEqual(self.hits('violet'),[])
    def test_existing_manual_path_does_not_expose_credential_like_metadata(self):
        manual=self.home/'Documents'/'password=fake-test-value'
        manual.mkdir()
        (manual/'a.txt').write_text('violet sample',encoding='utf-8')
        self.store.index('demo','password=fake-test-value/a.txt')
        self.assertNotIn('fake-test-value',json.dumps(self.hits('violet')))
    def test_text_line_endings_preserve_legacy_normalization(self):
        manual=self.home/'Documents'/'a.txt'
        manual.write_bytes(b'alpha\r\nbeta\rthird')
        self.store.index('demo','a.txt')
        hit=self.hits('alpha')[0]
        self.assertEqual(self.store.read('demo',hit['id'])['body'],'alpha\nbeta\nthird')
