import argparse, json
from store import Store, project_id

def data_directory(value):
    from pathlib import Path
    if not Path(value).is_absolute():
        raise argparse.ArgumentTypeError('Absolute directory required')
    return value

def main():
    p=argparse.ArgumentParser(description='Local AI memory operator console')
    p.add_argument('--home', type=data_directory)
    sub=p.add_subparsers(dest='cmd',required=True)
    for cmd in ('init','backup'):
        sub.add_parser(cmd)
    for cmd in ('status','index','unindex','reembed','allow-mcp','deny-mcp','search','read','context'):
        q=sub.add_parser(cmd)
        q.add_argument('project')
        if cmd=='index':
            q.add_argument('file',nargs='+')
        if cmd=='unindex':
            q.add_argument('file')
        if cmd=='allow-mcp':
            q.add_argument('--confirm-model-access',action='store_true',required=True)
            q.add_argument('--allow-archive',action='store_true')
        if cmd=='search':
            q.add_argument('query')
        if cmd=='read':
            q.add_argument('id')
            q.add_argument('--version',type=int)
        if cmd=='context':
            q.add_argument('--query',default='')
    folder=sub.add_parser('sync-folder')
    folder.add_argument('project')
    folder.add_argument('label')
    folder.add_argument('directory',type=data_directory)
    folder.add_argument('--confirm-folder-access',action='store_true',required=True,
                        help='confirm indexing the selected folder; enabled MCP clients can retrieve indexed content')
    a=p.parse_args()
    db=Store(a.home)
    if hasattr(a,'project'):
        project_id(a.project)
    if a.cmd=='init':
        r=db.status()
    elif a.cmd=='backup':
        r={'file':str(db.backup())}
    elif a.cmd=='index':
        r=[db.index(a.project,f) for f in a.file]
    elif a.cmd=='sync-folder':
        from folder_sync import sync_folder
        r=sync_folder(db,a.project,a.label,a.directory,confirmed=a.confirm_folder_access)
    elif a.cmd=='unindex':
        r=db.unindex(a.project,a.file)
    elif a.cmd=='reembed':
        r=db.reembed(a.project)
    elif a.cmd=='search':
        r=db.search(a.project,a.query)
    elif a.cmd=='read':
        r=db.read(a.project,a.id,a.version)
    elif a.cmd=='context':
        r=db.context(a.project,a.query)
    elif a.cmd in ('allow-mcp','deny-mcp'):
        for key,add in [('mcp_allowed_projects',a.cmd=='allow-mcp'),('mcp_archive_projects',getattr(a,'allow_archive',False))]:
            allowed=set(db.cfg.get(key,[]))
            (allowed.add if add else allowed.discard)(a.project)
            db.cfg[key]=sorted(allowed)
        f=db.root/'Config'/'settings.json'
        tmp=f.with_suffix('.new')
        with tmp.open('x',encoding='utf-8') as out:
            json.dump(db.cfg,out,ensure_ascii=False,indent=2)
        tmp.replace(f)
        r={'status':a.cmd,'project':a.project,'restart_mcp':True}
    else:
        r=db.status(a.project)
    print(json.dumps(r,ensure_ascii=False,indent=2))
if __name__=='__main__':
    main()
