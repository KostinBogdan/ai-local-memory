import asyncio, contextlib, json, shutil, sqlite3, sys, tempfile, unittest
from pathlib import Path
from store import Store, FOLDERS


class TestStore(unittest.TestCase):
    def setUp(self):
        self.directory=tempfile.TemporaryDirectory()
        self.addCleanup(self.directory.cleanup)
        self.root=Path(self.directory.name)
        self.s=Store(self.root)
    def test_layout_restore_revision_and_scope(self):
        self.assertTrue(all((self.root/p).is_dir() for p in FOLDERS))
        id=self.s.save('demo','project','Испытания','Решение по вентиляции')['id']
        self.assertEqual(self.s.save('demo','project','Другое имя','Решение по вентиляции')['id'],id)
        self.assertEqual(self.s.search('demo','вентиляц')['hits'][0]['id'],id)
        self.assertEqual(self.s.search('other','вентиляц')['hits'],[])
        self.s.update('demo',id,1,'Испытания','Новое рабочее решение')
        with self.assertRaises(ValueError):
            self.s.update('demo',id,1,'Ошибка','Конфликт версий')
        self.assertEqual(Store(self.root).context('demo')['recent'][0]['summary'],'Новое рабочее решение')
        self.assertIn('вентиляции',Store(self.root).read('demo',id,1)['body'])
    def test_credentials_and_archive(self):
        with self.assertRaises(ValueError):
            self.s.save('demo','working','Credentials','password=fake-test-value')
        with self.assertRaises(PermissionError):
            self.s.permitted('demo')
        id=self.s.save('demo','episode','Archive test','Synthetic data')['id']
        with self.assertRaises(PermissionError):
            self.s.delete('demo',id,1,False)
        self.s.delete('demo',id,1,True)
        self.assertEqual(self.s.search('demo','Synthetic')['hits'],[])
    def test_accessible_documents_and_backup(self):
        d=self.root/'Documents'
        (d/'a.txt').write_text('Акт испытаний 26157',encoding='utf-8')
        (d/'b.txt').write_text('Акт испытаний 26157',encoding='utf-8')
        (self.root/'private.txt').write_text('out of scope',encoding='utf-8')
        with self.assertRaises(ValueError):
            self.s.index('demo','../private.txt')
        for f in ('a.txt','b.txt'):
            self.s.index('demo',f)
        self.assertTrue(self.s.index('demo','a.txt')['unchanged'])
        self.s.unindex('demo','a.txt')
        self.assertEqual(len(self.s.search('demo','26157')['hits']),1)
        p=self.s.backup()
        target=self.root/'recovery'
        (target/'Memory').mkdir(parents=True)
        with contextlib.closing(sqlite3.connect(p)) as c:
            self.assertEqual(c.execute('PRAGMA integrity_check').fetchone()[0],'ok')
        shutil.copyfile(p,target/'Memory'/'memory.sqlite3')
        self.assertEqual(len(Store(target).search('demo','26157')['hits']),1)
        self.s.unindex('demo','b.txt')
        self.assertEqual(self.s.search('demo','26157')['hits'],[])
    def test_local_vector_retrieval_with_stub(self):
        self.s.model='synthetic-only'
        self.s.embed=lambda s, **kwargs: [1.,0.] if ('температура' in s or 'погода' in s) else [0.,1.]
        id=self.s.save('demo','shared','Замер','температура воздуха')['id']
        self.s.save('demo','shared','Электрика','монтаж рубильника')
        self.assertEqual(self.s.search('demo','погода',semantic=False)['hits'],[])
        q=self.s.search('demo','погода')
        self.assertEqual(q['mode'],'hybrid')
        self.assertEqual([x['id'] for x in q['hits']],[id])
