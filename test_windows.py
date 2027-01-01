import json, os, shutil, subprocess, sys, tempfile, unittest, zipfile
from pathlib import Path
from store import Store,FOLDERS

class Smoke(unittest.TestCase):
    def test_storage_mcp_and_backup(self):
        with tempfile.TemporaryDirectory() as tmp:
            root=Path(tmp)
            db=Store(root)
            self.assertTrue(all((root/f).is_dir() for f in FOLDERS))
            cfg=root/'Config'/'settings.json'
            cfg.write_text('{"mcp_allowed_projects":["demo"]}',encoding='utf-8')
            (root/'Scripts').mkdir()
            (root/'Scripts'/'server.py').write_bytes(Path(__file__).with_name('server.py').read_bytes())
            (root/'Scripts'/'store.py').write_bytes(Path(__file__).with_name('store.py').read_bytes())
            def run(calls):
                reqs=[{'id':0,'method':'initialize','params':{'protocolVersion':'2025-11-25','clientInfo':{'name':'test','version':'1'},'capabilities':{}}},{'method':'notifications/initialized'}]+calls
                data=''.join(json.dumps(dict(jsonrpc='2.0',**q))+'\n' for q in reqs).encode()
                out=subprocess.run([sys.executable,str(root/'Scripts'/'server.py')],env=dict(os.environ, AI_MEMORY_HOME=tmp),input=data,capture_output=True,timeout=30,check=True)
                replies=[json.loads(x)['result'] for x in out.stdout.splitlines()]
                self.assertEqual(replies[0]['protocolVersion'],'2025-11-25')
                return replies[1:]
            def call(n,**args): return {'id':2,'method':'tools/call','params':{'name':n,'arguments':args}}
            cat,first,forbidden=run([{'id':1,'method':'tools/list'},call('session_summary',project='demo',title='Test',summary='Проверка пройдена'),call('project_context',project='not-open')])
            self.assertEqual(len(cat['tools']),8)
            self.assertTrue(forbidden['isError'])
            id=json.loads(first['content'][0]['text'])['id']
            self.assertEqual(db.save('demo','episode','Again','Проверка пройдена')['id'],id)
            self.assertEqual(db.search('demo','провер')['hits'][0]['id'],id)
            ctx,=run([call('project_context',project='demo')])
            self.assertIn('Проверка пройдена',ctx['content'][0]['text'])
            db.update('demo',id,1,'Updated','Новая версия')
            self.assertEqual(db.read('demo',id,1)['body'],'Проверка пройдена')
            with self.assertRaises(ValueError): db.update('demo',id,1,'Conflict','Версия устарела')
            with self.assertRaises(ValueError): db.save('demo','working','Test','api_key=fake-secret')
            (root/'Documents'/'note.txt').write_text('Отдельный документ',encoding='utf-8')
            db.index('private','note.txt')
            self.assertEqual(len(db.search('private','документ')['hits']),1)
            with self.assertRaises(ValueError): db.index('private','../private.txt')
            with zipfile.ZipFile(root/'Documents'/'note.docx','w') as z:
                z.writestr('word/document.xml','<w:document xmlns:w="http://schemas.openxmlformats.org/wordprocessingml/2006/main"><w:p><w:r><w:t>Сметная проверка</w:t></w:r></w:p></w:document>')
            db.index('private','note.docx')
            self.assertEqual(len(db.search('private','сметная')['hits']),1)
            backup=db.backup()
            recovered=root/'recovered'/'Memory'; recovered.mkdir(parents=True)
            shutil.copyfile(backup,recovered/'memory.sqlite3')
            self.assertEqual(Store(recovered.parent).read('demo',id)['body'],'Новая версия')
            cfg.write_text('{"mcp_allowed_projects":[]}',encoding='utf-8')
            denied,=run([call('memory_read',project='demo',id=id)])
            self.assertTrue(denied['isError'])

if __name__=='__main__':
    unittest.main(verbosity=2)
