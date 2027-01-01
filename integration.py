import asyncio, contextlib, json, shutil, sqlite3, sys, tempfile, unittest
from pathlib import Path
from store import Store, FOLDERS


class TestStore(unittest.TestCase):
    def setUp(self):
        self.directory=tempfile.TemporaryDirectory()
        self.addCleanup(self.directory.cleanup)
        self.root=Path(self.directory.name)
        self.s=Store(self.root)
    def test_docx_content(self):
        from docx import Document
        d=Document();d.add_paragraph('Проверка текста документа');d.save(self.root/'Documents'/'d.docx')
        self.s.index('demo','d.docx')
        self.assertEqual(len(self.s.search('demo','документ')['hits']),1)
    def test_pdf_content(self):
        body=b'BT /F1 12 Tf 10 10 Td (Sample PDF content) Tj ET'
        objects=[b'<< /Type /Catalog /Pages 2 0 R >>',b'<< /Type /Pages /Kids [3 0 R] /Count 1 >>',
                 b'<< /Type /Page /Parent 2 0 R /MediaBox [0 0 200 200] /Resources << /Font << /F1 4 0 R >> >> /Contents 5 0 R >>',
                 b'<< /Type /Font /Subtype /Type1 /BaseFont /Helvetica >>',
                 b'<< /Length '+str(len(body)).encode()+b' >>\nstream\n'+body+b'\nendstream']
        out=b'%PDF-1.4\n'; offsets=[]
        for i,o in enumerate(objects,1):
            offsets.append(len(out));out+=f'{i} 0 obj\n'.encode()+o+b'\nendobj\n'
        xref=len(out)
        out+=b'xref\n0 6\n0000000000 65535 f \n'+b''.join(f'{x:010d} 00000 n \n'.encode() for x in offsets)
        out+=f'trailer\n<< /Size 6 /Root 1 0 R >>\nstartxref\n{xref}\n%%EOF\n'.encode()
        (self.root/'Documents'/'p.pdf').write_bytes(out)
        self.s.index('demo','p.pdf')
        self.assertEqual(len(self.s.search('demo','sample')['hits']),1)

class TestStdio(unittest.IsolatedAsyncioTestCase):
    async def test_two_independent_mcp_sessions(self):
        from mcp import ClientSession, StdioServerParameters
        from mcp.client.stdio import stdio_client
        with tempfile.TemporaryDirectory() as d:
            p=Path(d); scripts=p/'Scripts'; scripts.mkdir()
            for name in ('store.py','server.py'):
                shutil.copyfile(Path(__file__).with_name(name),scripts/name)
            cfg=p/'Config';cfg.mkdir()
            (cfg/'settings.json').write_text('{"mcp_allowed_projects":["demo"]}',encoding='utf-8')
            params=StdioServerParameters(command=sys.executable,args=[str(scripts/'server.py')], env={'AI_MEMORY_HOME':d})
            async with stdio_client(params) as (r,w),ClientSession(r,w) as client:
                await client.initialize()
                self.assertEqual({x.name for x in (await client.list_tools()).tools},
                    {'memory_save','memory_search','memory_read','memory_update','memory_delete','project_context','session_summary','memory_status'})
                self.assertTrue((await client.call_tool('project_context',{'project':'unapproved'})).isError)
                note=await client.call_tool('session_summary',{'project':'demo','title':'Test','summary':'Этап выполнен; следующий шаг проверка'})
                self.assertFalse(note.isError)
            async with stdio_client(params) as (r,w),ClientSession(r,w) as client:
                await client.initialize()
                actual=await client.call_tool('project_context',{'project':'demo','query':'проверка'})
                self.assertFalse(actual.isError)
                context=json.dumps(actual.model_dump(),ensure_ascii=False)
                self.assertIn('Этап выполнен',context)
if __name__=='__main__':
    unittest.main(verbosity=2)
