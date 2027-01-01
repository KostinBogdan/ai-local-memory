"""One-shot, operator-authorized local folder synchronization.

This is not a filesystem sandbox or a continuous watcher. MCP never authorizes
folder access or exposes the absolute registered location.
"""
import hashlib
import os
from pathlib import Path
import stat

from store import DOCUMENT_SUFFIXES, MAX_DOCUMENT_BYTES, SECRET, project_id

_WINDOWS = os.name == 'nt'


def _is_redirect(info):
    return stat.S_ISLNK(info.st_mode) or bool(
        getattr(info, 'st_file_attributes', 0) &
        getattr(stat, 'FILE_ATTRIBUTE_REPARSE_POINT', 0x400))


def _is_hidden(info):
    # Windows marks hidden files through attributes, not just a leading dot.
    return bool(getattr(info, 'st_file_attributes', 0) &
                getattr(stat, 'FILE_ATTRIBUTE_HIDDEN', 0x2))


def _identity(info):
    return str(info.st_dev), str(info.st_ino)


def _common_file_state(info):
    return (_identity(info), info.st_size, info.st_mtime_ns,
            stat.S_IFMT(info.st_mode), info.st_nlink)


def _file_state(info):
    # Compare like API with like API, including its ctime and birthtime.
    return (_common_file_state(info), info.st_ctime_ns,
            getattr(info, 'st_birthtime_ns', None))


def _same_open_file(path_info, handle_info):
    if not _WINDOWS:
        return _file_state(path_info) == _file_state(handle_info)
    # CPython Windows path stat reports birth time in st_ctime_ns for
    # compatibility, while handle fstat may report metadata change time.
    # Compare identity and common timestamps across APIs; compare ctime
    # separately before/after each API. No time tolerance or omitted identity.
    # https://github.com/python/cpython/issues/157671
    path_birth = getattr(path_info, 'st_birthtime_ns', None)
    handle_birth = getattr(handle_info, 'st_birthtime_ns', None)
    return (path_birth is not None and handle_birth is not None
            and path_birth == handle_birth
            and _common_file_state(path_info) == _common_file_state(handle_info))


def _root_info(root):
    # Reject redirected ancestors as well as a redirected source itself.
    current = root
    while True:
        info = current.lstat()
        if _is_redirect(info) or not stat.S_ISDIR(info.st_mode):
            raise OSError('redirected or unavailable directory')
        if current == current.parent:
            break
        current = current.parent
    return root.lstat()


def _checked_info(root, path, identity, directory=False):
    if _identity(_root_info(root)) != identity:
        raise OSError('registered directory identity changed')
    relative = path.relative_to(root)
    current = root
    for part in relative.parts:
        current /= part
        info = current.lstat()
        if _is_hidden(info):
            raise OSError('hidden source')
        if _is_redirect(info) or str(info.st_dev) != identity[0]:
            raise OSError('redirected or cross-device source')
        if current != path and not stat.S_ISDIR(info.st_mode):
            raise OSError('source ancestor is not a directory')
    info = path.lstat()
    if directory:
        if not stat.S_ISDIR(info.st_mode):
            raise OSError('not a directory')
    elif not stat.S_ISREG(info.st_mode) or info.st_nlink != 1:
        raise OSError('not a single-link regular file')
    return info


def _read(root, path, identity):
    info = _checked_info(root, path, identity)
    if info.st_size > MAX_DOCUMENT_BYTES:
        raise ValueError('maximum file size 10 MiB')
    flags = os.O_RDONLY | getattr(os, 'O_NOFOLLOW', 0) | getattr(os, 'O_NONBLOCK', 0) | getattr(os, 'O_BINARY', 0)
    fd = os.open(path, flags)
    with os.fdopen(fd, 'rb') as fp:
        opened = os.fstat(fp.fileno())
        if not stat.S_ISREG(opened.st_mode) or opened.st_nlink != 1 or not _same_open_file(info, opened):
            raise OSError('file changed before open')
        data = fp.read(MAX_DOCUMENT_BYTES + 1)
        after = os.fstat(fp.fileno())
        checked = _checked_info(root, path, identity)
        if (_file_state(opened) != _file_state(after)
                or _file_state(info) != _file_state(checked)
                or not _same_open_file(checked, after)):
            raise OSError('file changed during read')
    if len(data) > MAX_DOCUMENT_BYTES:
        raise ValueError('maximum file size 10 MiB')
    return data


def _scan(root, identity):
    """Return safely observed supported file candidates, unavailable paths, and completeness."""
    files, unavailable = {}, set()
    complete = True
    stack = [root]
    while stack:
        directory = stack.pop()
        try:
            _checked_info(root, directory, identity, directory=True)
            entries = sorted(directory.iterdir(), key=lambda p: p.name)
            _checked_info(root, directory, identity, directory=True)
        except OSError:
            complete = False
            continue
        for path in entries:
            if path.name.startswith('.'):
                continue
            relative = path.relative_to(root).as_posix()
            try:
                info = path.lstat()
            except OSError:
                unavailable.add(relative)
                complete = False
                continue
            if _is_hidden(info):
                continue
            if _is_redirect(info) or str(info.st_dev) != identity[0]:
                unavailable.add(relative)
                # A redirected directory may hide earlier descendants: no removal.
                complete = False
                continue
            if stat.S_ISDIR(info.st_mode):
                stack.append(path)
            elif path.suffix.lower() in DOCUMENT_SUFFIXES:
                if stat.S_ISREG(info.st_mode) and info.st_nlink == 1:
                    files[relative] = path
                else:
                    unavailable.add(relative)
    return files, unavailable, complete


def _cached_status(c, project, label, status):
    c.execute("""UPDATE folder_sync_files SET status=?
                 WHERE project=? AND label=? AND status!='removed'""",
              (status, project, label))


def sync_folder(store, project, label, directory, *, confirmed=False):
    project_id(project)
    project_id(label)
    if SECRET.search(label):
        raise ValueError('possible credential in folder label')
    if not confirmed:
        raise PermissionError('operator must explicitly approve the directory')
    root = Path(directory)
    if not root.is_absolute() or '..' in root.parts or root == root.parent:
        raise ValueError('choose an absolute non-root directory without traversal')
    if root.is_relative_to(store.root) or store.root.is_relative_to(root):
        raise ValueError('selected folder must not overlap the private data directory')
    result = {'project': project, 'label': label, 'status': 'complete',
              'indexed': 0, 'unchanged': 0, 'removed': 0, 'unavailable': 0, 'errors': 0}
    # Serialize local writers, including other manual syncs. Never change a source
    # manifest independently of the corresponding search records.
    with store.conn() as c:
        c.execute('BEGIN IMMEDIATE')
        previous = c.execute(
            'SELECT * FROM folder_sync_roots WHERE project=? AND label=?',
            (project,label)).fetchone()
        if previous is not None and Path(previous['root']) != root:
            raise ValueError('label already bound to another folder')
        try:
            info = _root_info(root)
        except OSError:
            if previous is None:
                raise ValueError('choose an existing, non-redirected directory') from None
            _cached_status(c,project,label,'unavailable')
            result['status']='offline'
            result['unavailable']=c.execute(
                "SELECT count(*) FROM folder_sync_files WHERE project=? AND label=? AND status='unavailable'",
                (project,label)).fetchone()[0]
            return result
        identity = _identity(info)
        if previous is not None and identity != (previous['device'],previous['inode']):
            _cached_status(c,project,label,'unavailable')
            result['status']='offline'
            result['unavailable']=c.execute(
                "SELECT count(*) FROM folder_sync_files WHERE project=? AND label=? AND status='unavailable'",
                (project,label)).fetchone()[0]
            return result
        # If the directory is detached/replaced during the scan, keep the old
        # snapshot instead of committing changes from an interrupted source.
        c.execute('SAVEPOINT folder_sync_snapshot')
        if previous is None:
            c.execute('INSERT INTO folder_sync_roots VALUES(?,?,?,?,?)',
                      (project,label,str(root),*identity))
        old = {r['relative_path']:r for r in c.execute(
            'SELECT * FROM folder_sync_files WHERE project=? AND label=?',
            (project,label))}
        files, blocked, complete = _scan(root,identity)
        for relative,path in files.items():
            prior=old.get(relative)
            source=f'.kostcore/{label}/{relative}'
            try:
                if SECRET.search(relative):
                    raise ValueError('possible credential in source path')
                data=_read(root,path,identity)
            except OSError:
                blocked.add(relative)
                complete=False
                continue
            except ValueError:
                result['errors']+=1
                if prior is not None and prior['status']!='removed':
                    c.execute('UPDATE folder_sync_files SET status=? WHERE project=? AND source=?',
                              ('error',project,source))
                continue
            fingerprint=hashlib.sha256(data).hexdigest()
            if prior is not None and prior['status']!='removed' and fingerprint==prior['fingerprint'] and c.execute(
                'SELECT 1 FROM sources WHERE project=? AND source=?',(project,source)).fetchone():
                c.execute('UPDATE folder_sync_files SET status=? WHERE project=? AND source=?',
                          ('indexed',project,source))
                result['unchanged']+=1
                continue
            try:
                prepared=store._prepare_document(path.name,data)
            except Exception:
                # Extraction/size/heuristic credential errors are per-file. Do not
                # leak exception messages or throw away the previous readable snapshot.
                result['errors']+=1
                if prior is not None and prior['status']!='removed':
                    c.execute('UPDATE folder_sync_files SET status=? WHERE project=? AND source=?',
                              ('error',project,source))
                continue
            store._index_prepared(c,project,source,prepared)
            version=1 if prior is None else prior['source_version']+1
            c.execute("""INSERT INTO folder_sync_files VALUES(?,?,?,?,?,?,?)
                         ON CONFLICT(project,label,relative_path) DO UPDATE SET
                         fingerprint=excluded.fingerprint,source_version=excluded.source_version,status=excluded.status""",
                      (project,label,relative,source,fingerprint,version,'indexed'))
            result['indexed']+=1
        # A partial scan or root replacement must never be treated as deletion.
        try:
            same_root = _identity(_root_info(root))==identity
        except OSError:
            same_root=False
        if not same_root:
            c.execute('ROLLBACK TO folder_sync_snapshot')
            c.execute('RELEASE folder_sync_snapshot')
            _cached_status(c,project,label,'unavailable')
            result.update(status='offline',indexed=0,unchanged=0,removed=0,errors=0)
            result['unavailable']=c.execute(
                "SELECT count(*) FROM folder_sync_files WHERE project=? AND label=? AND status='unavailable'",
                (project,label)).fetchone()[0]
            store.log(c,'folder_sync_offline',None,project)
            return result
        c.execute('RELEASE folder_sync_snapshot')
        for relative,prior in old.items():
            if prior['status']=='removed':
                continue
            if relative in blocked or (relative not in files and not complete):
                c.execute('UPDATE folder_sync_files SET status=? WHERE project=? AND source=?',
                          ('unavailable',project,prior['source']))
            elif relative not in files:
                store._unlink_source(c,project,prior['source'])
                c.execute('UPDATE folder_sync_files SET status=? WHERE project=? AND source=?',
                          ('removed',project,prior['source']))
                result['removed']+=1
        result['unavailable']=len(blocked | {
            r['relative_path'] for r in c.execute(
                "SELECT relative_path FROM folder_sync_files WHERE project=? AND label=? AND status='unavailable'",
                (project,label))})
        if not complete or result['errors'] or result['unavailable']:
            result['status']='partial'
        store.log(c,'folder_sync',None,project)
    return result
