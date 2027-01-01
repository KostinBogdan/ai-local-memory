import contextlib, hashlib, io, json, math, os, re, sqlite3, struct, urllib.request, uuid
from datetime import datetime, timezone
from pathlib import Path

def data_root():
    value = os.environ.get('AI_MEMORY_HOME')
    if not value or not Path(value).is_absolute():
        raise ValueError('Set AI_MEMORY_HOME to an absolute private data directory')
    return Path(value).resolve()
    
PROFILE_PROJECT_KEYS = ('read_projects', 'write_projects', 'archive_projects')

def validate_settings(cfg):
    if not isinstance(cfg, dict):
        raise ValueError('Expected settings object')
    for key in ('mcp_allowed_projects', 'mcp_archive_projects'):
        projects = cfg.get(key, [])
        if not isinstance(projects, list) or not all(isinstance(p, str) and PROJ.fullmatch(p) for p in projects):
            raise ValueError('Expected list of project slugs')
    if 'mcp_profiles' in cfg:
        profiles = cfg['mcp_profiles']
        if not isinstance(profiles, dict):
            raise ValueError('Expected object of local MCP profiles')
        if cfg.get('mcp_allowed_projects') or cfg.get('mcp_archive_projects'):
            raise ValueError('Legacy grants must be empty in profile mode')
        for name, profile in profiles.items():
            if not isinstance(name, str) or not PROJ.fullmatch(name):
                raise ValueError('Invalid local MCP profile name')
            if not isinstance(profile, dict) or set(profile) != set(PROFILE_PROJECT_KEYS):
                raise ValueError('Invalid local MCP profile grants')
            for key in PROFILE_PROJECT_KEYS:
                projects = profile[key]
                if (not isinstance(projects, list) or
                        not all(isinstance(p, str) and PROJ.fullmatch(p) for p in projects) or
                        len(projects) != len(set(projects))):
                    raise ValueError('Invalid project list in local MCP profile')
            readable = set(profile['read_projects'])
            if not set(profile['write_projects']) <= readable or not set(profile['archive_projects']) <= readable:
                raise ValueError('Write and archive projects must also be readable')
    return cfg

def _unique_settings_keys(pairs):
    result = {}
    for key, value in pairs:
        if key in result:
            raise ValueError('Duplicate settings key')
        result[key] = value
    return result

def load_settings(path):
    if not path.exists():
        return {}
    return validate_settings(json.loads(path.read_text(encoding='utf-8-sig'),
                                       object_pairs_hook=_unique_settings_keys))

FOLDERS = 'Memory Documents Backups Config'.split()
DOCUMENT_SUFFIXES = {'.txt', '.md', '.csv', '.docx', '.pdf'}
MAX_DOCUMENT_BYTES = 10 * 1024 * 1024
KINDS = ('working', 'long_term', 'project', 'episode', 'shared', 'document')
PROJ = re.compile(r'[a-z0-9][a-z0-9_-]{0,63}\Z')
SECRET = re.compile(r'(?i)-----BEGIN [^-\n]*PRIVATE KEY-----|\b(?:sk-[\w-]{16,}|gh[pousr]_[\w]{20,}|github_pat_[\w_]{20,}|AKIA[A-Z0-9]{16})\b|(?:token|api[_ -]?key|password|пароль|секрет)\s*[:=]\s*[^\s]{4,}')
def now():
    return datetime.now(timezone.utc).isoformat()
def project_id(s):
    if not PROJ.fullmatch(s):
        raise ValueError('project must be a lowercase slug such as demo-project')
    return s
def safe_text(title, body):
    if not title.strip() or len(title) > 240 or not body.strip() or len(body) > 16000:
        raise ValueError('title 1–240 and body 1–16000 characters required')
    if SECRET.search(title + '\n' + body):
        raise ValueError('possible credential; content not stored')
def digest(s):
    return hashlib.sha256(s.encode('utf-8')).hexdigest()

class Store:
    def __init__(self, root=None):
        self.root = data_root() if root is None else Path(root).resolve()
        for folder in FOLDERS:
            p = self.root / folder
            if p.resolve() != p:
                raise ValueError(f'redirected workspace directory: {folder}')
            p.mkdir(parents=True, exist_ok=True)
        self.db = self.root / 'Memory' / 'memory.sqlite3'
        f = self.root / 'Config' / 'settings.json'
        if self.db.resolve() != self.db or f.resolve() != f:
            raise ValueError('redirected database or config')
        self.cfg = load_settings(f)
        self.model = self.cfg.get('embedding_model', '')
        self.embedding_backend = self.cfg.get('embedding_backend', 'ollama')
        if self.embedding_backend not in {'ollama','llama_local'}:
            raise ValueError('invalid embedding_backend')
        if self.model and not re.fullmatch(r'[a-zA-Z0-9_.:-]{1,100}', self.model):
            raise ValueError('invalid embedding_model')
        with self.conn() as c:
            c.execute('PRAGMA journal_mode=WAL')
            c.executescript("""
            CREATE TABLE IF NOT EXISTS items(id TEXT PRIMARY KEY, project TEXT NOT NULL, kind TEXT NOT NULL,
              title TEXT NOT NULL, body TEXT NOT NULL, sha TEXT NOT NULL, created TEXT NOT NULL,
              updated TEXT NOT NULL, version INTEGER NOT NULL, deleted INTEGER NOT NULL DEFAULT 0);
            CREATE UNIQUE INDEX IF NOT EXISTS live_dupe ON items(project,kind,sha) WHERE deleted=0;
            CREATE INDEX IF NOT EXISTS project_recent ON items(project,deleted,updated);
            CREATE TABLE IF NOT EXISTS revisions(id TEXT, version INTEGER, title TEXT, body TEXT, saved TEXT,
              PRIMARY KEY(id,version), FOREIGN KEY(id) REFERENCES items(id));
            CREATE TABLE IF NOT EXISTS audit(seq INTEGER PRIMARY KEY, ts TEXT, action TEXT, id TEXT, project TEXT);
            CREATE TABLE IF NOT EXISTS vectors(id TEXT PRIMARY KEY, model TEXT, dims INTEGER, data BLOB,
              FOREIGN KEY(id) REFERENCES items(id));
            CREATE TABLE IF NOT EXISTS sources(project TEXT, source TEXT, chunk INTEGER, id TEXT,
              PRIMARY KEY(project,source,chunk), FOREIGN KEY(id) REFERENCES items(id));
            CREATE TABLE IF NOT EXISTS folder_sync_roots(project TEXT NOT NULL, label TEXT NOT NULL,
              root TEXT NOT NULL, device TEXT NOT NULL, inode TEXT NOT NULL, PRIMARY KEY(project,label));
            CREATE TABLE IF NOT EXISTS folder_sync_files(project TEXT NOT NULL, label TEXT NOT NULL,
              relative_path TEXT NOT NULL, source TEXT NOT NULL, fingerprint TEXT,
              source_version INTEGER NOT NULL, status TEXT NOT NULL,
              PRIMARY KEY(project,label,relative_path), UNIQUE(project,source),
              FOREIGN KEY(project,label) REFERENCES folder_sync_roots(project,label));
            CREATE VIRTUAL TABLE IF NOT EXISTS idx USING fts5(id UNINDEXED,title,body,tokenize='unicode61');
            """)
    @contextlib.contextmanager
    def conn(self):
        c = sqlite3.connect(self.db, timeout=20)
        c.row_factory = sqlite3.Row
        c.execute('PRAGMA foreign_keys=ON')
        try:
            with c:
                yield c
        finally:
            c.close()
    def permissions(self):
        f=self.root / 'Config' / 'settings.json'
        if f.resolve()!=f:
            raise PermissionError('redirected settings file')
        return load_settings(f)
    def permitted(self, project, operation='read', *, profile=None):
        project_id(project)
        if operation not in ('read', 'write', 'archive'):
            raise PermissionError('unsupported local MCP permission')
        cfg = self.permissions()
        if 'mcp_profiles' in cfg:
            # Empty profile mode still denies unprofiled sessions. Never fall
            # back to legacy grants for a missing/revoked selected profile.
            selected = cfg['mcp_profiles'].get(profile)
            if selected is None or project not in selected[operation+'_projects']:
                raise PermissionError('project operation not granted by local MCP profile')
        else:
            if profile is not None or project not in cfg.get('mcp_allowed_projects', []):
                raise PermissionError('project not enabled for MCP by the local operator')
            if operation == 'archive' and project not in cfg.get('mcp_archive_projects', []):
                raise PermissionError('MCP archive not enabled by local operator')
        return project
    def log(self,c, action, id, project):
        c.execute('INSERT INTO audit(ts,action,id,project) VALUES(?,?,?,?)',(now(),action,id,project))
    def embed(self,s, *, query=False):
        if not self.model:
            return None
        class NoRedirect(urllib.request.HTTPRedirectHandler):
            def redirect_request(self,*args,**kwargs):
                return None
        op = urllib.request.build_opener(urllib.request.ProxyHandler({}),NoRedirect())
        if self.embedding_backend=='llama_local':
            url='http://127.0.0.1:11437/v1/embeddings'
            prompt=('task: search result | query: ' if query else 'title: none | text: ')+s[:3800]
            payload={'model':self.model,'input':prompt}
        else:
            url='http://127.0.0.1:11434/api/embed'
            payload={'model':self.model,'input':s}
        req=urllib.request.Request(url,data=json.dumps(payload).encode(),
            headers={'Content-Type':'application/json'})
        try:
            with op.open(req,timeout=8) as response:
                data=json.loads(response.read(1500000))
            v=data['data'][0]['embedding'] if self.embedding_backend=='llama_local' else data['embeddings'][0]
            if not (0 < len(v) <= 8192 and all(isinstance(x,(int,float)) and math.isfinite(x) for x in v)):
                return None
            norm=math.sqrt(sum(x*x for x in v))
            return [x/norm for x in v] if norm and math.isfinite(norm) else None
        except (OSError, ValueError, KeyError, IndexError, TypeError):
            return None
    def _vector(self,c,id,v):
        c.execute('DELETE FROM vectors WHERE id=?',(id,))
        if v:
            c.execute('INSERT INTO vectors VALUES(?,?,?,?)',(id,self.model,len(v),struct.pack(f'<{len(v)}f',*v)))
    def _save(self,c,project,kind,title,body,v):
        h=digest(body.strip())
        dup=c.execute('SELECT id,version FROM items WHERE project=? AND kind=? AND sha=? AND deleted=0',(project,kind,h)).fetchone()
        if dup:
            return dict(dup)|{'duplicate':True}
        id=uuid.uuid4().hex
        t=now()
        c.execute('INSERT INTO items VALUES(?,?,?,?,?,?,?,?,?,0)',(id,project,kind,title,body,h,t,t,1))
        c.execute('INSERT INTO revisions VALUES(?,?,?,?,?)',(id,1,title,body,t))
        c.execute('INSERT INTO idx VALUES(?,?,?)',(id,title,body))
        self._vector(c,id,v)
        self.log(c,'save',id,project)
        return {'id':id,'version':1,'duplicate':False,'vector_indexed':bool(v)}
    def save(self,project,kind,title,body):
        project_id(project)
        if kind not in KINDS or kind == 'document':
            raise ValueError('invalid kind; documents must be indexed via local CLI')
        safe_text(title,body)
        v=self.embed(title+'\n'+body)
        with self.conn() as c:
            c.execute('BEGIN IMMEDIATE')
            return self._save(c,project,kind,title,body,v)
    def read(self, project,id,version=None):
        project_id(project)
        with self.conn() as c:
            r=c.execute('SELECT * FROM items WHERE id=? AND project=? AND deleted=0',(id,project)).fetchone()
            if not r:
                raise LookupError('record not found')
            d=dict(r)
            if version is not None:
                v=c.execute('SELECT version,title,body,saved FROM revisions WHERE id=? AND version=?',(id,version)).fetchone()
                if not v:
                    raise LookupError('version not found')
                d.update(dict(v))
            self.log(c,'read',id,project)
            if d['kind']=='document':
                d.update(self._source_refs(c,project,id))
            d.pop('sha',None); d.pop('deleted',None)
            return d
    def update(self,project,id,expected_version,title,body):
        project_id(project); safe_text(title,body)
        v=self.embed(title+'\n'+body)
        with self.conn() as c:
            c.execute('BEGIN IMMEDIATE')
            r=c.execute('SELECT version,kind FROM items WHERE id=? AND project=? AND deleted=0',(id,project)).fetchone()
            if not r or r['version']!=expected_version:
                raise ValueError('missing record or version conflict')
            if r['kind']=='document':
                raise ValueError('reindex the authorized local source')
            n=expected_version+1; t=now()
            c.execute('UPDATE items SET title=?,body=?,sha=?,updated=?,version=? WHERE id=?',(title,body,digest(body.strip()),t,n,id))
            c.execute('INSERT INTO revisions VALUES(?,?,?,?,?)',(id,n,title,body,t))
            c.execute('DELETE FROM idx WHERE id=?',(id,))
            c.execute('INSERT INTO idx VALUES(?,?,?)',(id,title,body))
            self._vector(c,id,v); self.log(c,'update',id,project)
            return {'id':id,'version':n,'vector_indexed':bool(v)}
    def _hide(self,c,id,project):
        c.execute('UPDATE items SET deleted=1,updated=? WHERE id=?',(now(),id))
        c.execute('DELETE FROM idx WHERE id=?',(id,))
        self._vector(c,id,None); self.log(c,'archive',id,project)
    def delete(self,project,id,expected_version,confirmed):
        project_id(project)
        if not confirmed:
            raise PermissionError('requires explicit operator authorization for this record')
        with self.conn() as c:
            c.execute('BEGIN IMMEDIATE')
            r=c.execute('SELECT version,kind FROM items WHERE id=? AND project=? AND deleted=0',(id,project)).fetchone()
            if not r or r['version']!=expected_version:
                raise ValueError('missing record or version conflict')
            if r['kind']=='document':
                raise ValueError('use local unindex')
            self._hide(c,id,project)
            return {'id':id,'archived':True,'physical_erase':False}
    def search(self,project,query,limit=8,semantic=True):
        project_id(project)
        if not 1<=limit<=30 or len(query)>1000:
            raise ValueError('limit 1–30; query <=1000 characters')
        terms=re.findall(r'[^\W_]+',query,flags=re.UNICODE)[:16]
        q=' OR '.join('"' + t + '"*' for t in terms)
        v=self.embed(query,query=True) if semantic and query.strip() else None
        with self.conn() as c:
            rows=c.execute("""SELECT i.id FROM idx JOIN items i ON idx.id=i.id
                 WHERE idx MATCH ? AND i.project=? AND i.deleted=0 ORDER BY bm25(idx) LIMIT 60""",(q,project)).fetchall() if q else []
            scores={}
            for n,r in enumerate(rows):
                scores[r['id']]=1/(20+n)
            if v:
                sr=[]
                for r in c.execute('SELECT v.id,v.data FROM vectors v JOIN items i ON i.id=v.id WHERE i.project=? AND i.deleted=0 AND v.model=? AND v.dims=?',(project,self.model,len(v))):
                    dot=sum(a*b for a,b in zip(v,struct.unpack(f'<{len(v)}f',r['data'])))
                    if dot >= .25:
                        sr.append((dot,r['id']))
                for n,(_,id) in enumerate(sorted(sr,reverse=True)[:60]):
                    scores[id]=scores.get(id,0)+1/(20+n)
            ids=sorted(scores,key=lambda id:(-scores[id],id))[:limit]
            hits=[dict(c.execute('SELECT id,kind,title,version,updated FROM items WHERE id=?',(id,)).fetchone()) for id in ids]
            for hit in hits:
                if hit['kind']=='document':
                    hit.update(self._source_refs(c,project,hit['id']))
            self.log(c,'search',None,project)
            return {'hits':hits,'mode':'hybrid' if v else 'fts','query_vector_available':bool(v)}
    def context(self,project,query='',limit=8):
        project_id(project)
        if not 1<=limit<=20:
            raise ValueError('limit 1–20')
        with self.conn() as c:
            recent=[dict(r) for r in c.execute("""SELECT id,kind,title,version,updated,substr(body,1,1200) AS summary FROM items
                WHERE project=? AND deleted=0 AND kind IN ('project','episode','long_term','working','shared')
                ORDER BY updated DESC LIMIT ?""",(project,limit))]
            self.log(c,'context',None,project)
        return {'project':project,'recent':recent,'related':self.search(project,query,limit)['hits'] if query.strip() else []}
    def _source_refs(self,c,project,id):
        rows=c.execute("""
            SELECT s.source,s.chunk,f.label,f.relative_path,f.source_version,f.status
            FROM sources s LEFT JOIN folder_sync_files f ON f.project=s.project AND f.source=s.source
            WHERE s.project=? AND s.id=? ORDER BY s.source,s.chunk LIMIT 17
        """,(project,id)).fetchall()
        refs=[]
        for row in rows[:16]:
            ref=dict(row)
            if ref['label'] is None:
                ref['relative_path']=ref['source']
                ref['status']='manual'
            if SECRET.search(ref['source']):
                ref.update(source=None,label=None,relative_path=None,status='redacted')
            refs.append(ref)
        return {'sources':refs,'sources_truncated':len(rows)>16}
    def _source(self,relative):
        base=(self.root/'Documents').resolve()
        if base != self.root/'Documents':
            raise ValueError('Documents cannot be redirected')
        rel=Path(relative)
        p=(base/rel).resolve()
        if rel.is_absolute() or '..' in rel.parts or not p.is_relative_to(base) or p != base/rel:
            raise ValueError('supply a normal relative path under Documents')
        if p.suffix.lower() not in DOCUMENT_SUFFIXES or any(x.startswith('.') for x in rel.parts):
            raise ValueError('unsupported or hidden file')
        return p,p.relative_to(base).as_posix()
    def _unlink_source(self,c,project,source):
        ids=c.execute('SELECT id FROM sources WHERE project=? AND source=?',(project,source)).fetchall()
        c.execute('DELETE FROM sources WHERE project=? AND source=?',(project,source))
        for row in ids:
            id=row[0]
            if not c.execute('SELECT 1 FROM sources WHERE id=?',(id,)).fetchone():
                self._hide(c,id,project)
        return len(ids)
    def index(self,project,relative):
        project_id(project); p,source=self._source(relative)
        # Use the same regular-file, link and identity checks as folder sync.
        from folder_sync import _read, _root_info, _identity
        base=self.root/'Documents'
        raw=_read(base,p,_identity(_root_info(base)))
        results=self._prepare_document(p.name,raw)
        with self.conn() as c:
            c.execute('BEGIN IMMEDIATE')
            return self._index_prepared(c,project,source,results)
    def _prepare_document(self,name,raw):
        if len(raw)>MAX_DOCUMENT_BYTES:
            raise ValueError('maximum file size 10 MiB')
        suffix=Path(name).suffix.lower()
        if suffix not in DOCUMENT_SUFFIXES:
            raise ValueError('unsupported file')
        if suffix=='.pdf':
            try:
                from pypdf import PdfReader
            except ImportError as e:
                raise ValueError('PDF text extraction requires optional pypdf. Export a UTF-8 text copy locally.') from e
            pdf=PdfReader(io.BytesIO(raw))
            if len(pdf.pages)>200 or pdf.is_encrypted:
                raise ValueError('PDF must be unencrypted and at most 200 pages')
            s='\n'.join(page.extract_text() or '' for page in pdf.pages)
        elif suffix=='.docx':
            import zipfile
            import xml.etree.ElementTree as ET
            with zipfile.ZipFile(io.BytesIO(raw)) as z:
                if sum(i.file_size for i in z.infolist())>40*1024*1024:
                    raise ValueError('DOCX decompression limit exceeded')
                xml=z.read('word/document.xml')
            if b'<!DOCTYPE' in xml.upper() or b'<!ENTITY' in xml.upper():
                raise ValueError('unsafe DOCX XML')
            doc=ET.fromstring(xml)
            ns='{http://schemas.openxmlformats.org/wordprocessingml/2006/main}'
            s='\n'.join(''.join(t.text or '' for t in paragraph.iter(ns+'t')) for paragraph in doc.iter(ns+'p'))
        else:
            s=raw.decode('utf-8-sig').replace('\r\n','\n').replace('\r','\n')
        if not s.strip() or len(s)>200000 or SECRET.search(s):
            raise ValueError('empty, extraction too large, or possible credentials; not indexed')
        chunks=[s[i:i+2000].strip() for i in range(0,len(s),1800)]
        chunks=[t for t in chunks if t]
        results=[]
        for n,b in enumerate(chunks,1):
            title=f'{name[:200]} #{n}'
            safe_text(title,b)
            results.append((title,b,self.embed(title+'\n'+b)))
        return results
    def _index_prepared(self,c,project,source,results):
        prior=c.execute('SELECT i.sha FROM sources s JOIN items i ON i.id=s.id WHERE s.project=? AND s.source=? ORDER BY s.chunk',(project,source)).fetchall()
        if [r[0] for r in prior]==[digest(b) for _,b,_ in results]:
            return {'source':source,'chunks':len(prior),'unchanged':True}
        self._unlink_source(c,project,source)
        for n,(title,b,v) in enumerate(results,1):
            r=self._save(c,project,'document',title,b,v)
            c.execute('INSERT INTO sources VALUES(?,?,?,?)',(project,source,n,r['id']))
        self.log(c,'index',None,project)
        return {'source':source,'chunks':len(results),'unchanged':False}
    def unindex(self,project,relative):
        project_id(project); _,source=self._source(relative)
        with self.conn() as c:
            c.execute('BEGIN IMMEDIATE')
            n=self._unlink_source(c,project,source)
            self.log(c,'unindex',None,project)
        return {'source':source,'removed_links':n}
    def reembed(self,project):
        project_id(project)
        if not self.model:
            raise ValueError('enable a local embedding model first')
        with self.conn() as c:
            rows=c.execute('SELECT id,version,title,body FROM items WHERE project=? AND deleted=0',(project,)).fetchall()
        count=0
        for r in rows:
            v=self.embed(r['title']+'\n'+r['body'])
            if not v:
                raise RuntimeError(f'local embeddings unavailable; completed {count}')
            with self.conn() as c:
                c.execute('BEGIN IMMEDIATE')
                if c.execute('SELECT 1 FROM items WHERE id=? AND version=? AND deleted=0',(r['id'],r['version'])).fetchone():
                    self._vector(c,r['id'],v); count+=1
        return {'indexed':count,'model':self.model}
    def status(self,project=None):
        args=(project,) if project is not None else ()
        where=' AND project=?' if args else ''
        with self.conn() as c:
            count=c.execute('SELECT count(*) FROM items WHERE deleted=0'+where,args).fetchone()[0]
            vectors=c.execute('SELECT count(*) FROM vectors v JOIN items i ON i.id=v.id WHERE i.deleted=0 AND v.model=?'+where,(self.model,*args)).fetchone()[0]
            return {'active_records':count,'vectors_for_current_model':vectors,'embedding_model':self.model or None,'schema':1}
    def backup(self):
        target=self.root/'Backups'/f'memory-{datetime.now(timezone.utc):%Y%m%dT%H%M%S}-{uuid.uuid4().hex[:8]}.sqlite3'
        temp=target.with_suffix('.partial')
        try:
            with self.conn() as src, contextlib.closing(sqlite3.connect(temp)) as dst:
                src.backup(dst)
                if dst.execute('PRAGMA integrity_check').fetchone()[0]!='ok':
                    raise RuntimeError('backup integrity check failed')
            os.replace(temp,target)
        finally:
            temp.unlink(missing_ok=True)
        with self.conn() as c:
            self.log(c,'backup',None,None)
        return target
