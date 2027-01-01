import argparse, json, os
from store import Store, project_id, validate_settings

def data_directory(value):
    from pathlib import Path
    if not Path(value).is_absolute():
        raise argparse.ArgumentTypeError('Absolute directory required')
    return value

def change_settings(db, mutate):
    # All CLI settings writers use the same exclusive temp path. Read the
    # latest grants only after acquiring it, so a stale CLI snapshot cannot
    # resurrect permissions another supported CLI writer revoked.
    target=db.root/'Config'/'settings.json'
    tmp=target.with_suffix('.new')
    created=False
    try:
        with tmp.open('x',encoding='utf-8') as out:
            created=True
            cfg=db.permissions()
            result=mutate(cfg)
            validate_settings(cfg)
            json.dump(cfg,out,ensure_ascii=False,indent=2)
            out.flush()
            os.fsync(out.fileno())
        tmp.replace(target)
        created=False
        return result
    finally:
        if created:
            tmp.unlink(missing_ok=True)

def change_legacy(cfg,args):
    if 'mcp_profiles' in cfg:
        raise ValueError('Profile mode active; use profile-set or profile-revoke')
    for key,add in [('mcp_allowed_projects',args.cmd=='allow-mcp'),
                    ('mcp_archive_projects',getattr(args,'allow_archive',False))]:
        allowed=set(cfg.get(key,[]))
        (allowed.add if add else allowed.discard)(args.project)
        cfg[key]=sorted(allowed)
    return {'status':args.cmd,'project':args.project,'restart_mcp':True}

def change_profile(cfg,args):
    name=project_id(args.profile)
    if args.cmd=='profile-revoke':
        if name not in cfg.get('mcp_profiles', {}):
            raise ValueError('Local MCP profile not found')
        del cfg['mcp_profiles'][name]
        # Retain the empty profile mode marker: no fallback to legacy grants.
        return {'status':'profile-revoke','profile':name}
    if 'mcp_profiles' not in cfg:
        if (cfg.get('mcp_allowed_projects') or cfg.get('mcp_archive_projects')) and not args.migrate_legacy:
            raise ValueError('Legacy grants exist; explicitly migrate using --migrate-legacy')
        cfg['mcp_allowed_projects']=[]
        cfg['mcp_archive_projects']=[]
        cfg['mcp_profiles']={}
    cfg['mcp_profiles'][name]={'read_projects':sorted(args.read),
                             'write_projects':sorted(args.write),
                             'archive_projects':sorted(args.archive)}
    return {'status':'profile-set','profile':name,'mode':'profiles'}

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
    sub.add_parser('profile-list',help='show local MCP permission mode and grants')
    profile=sub.add_parser('profile-set',help='replace one named local profile grants')
    profile.add_argument('profile')
    for permission in ('read','write','archive'):
        profile.add_argument('--'+permission,action='append',default=[],metavar='PROJECT')
    profile.add_argument('--confirm-model-access',action='store_true',required=True)
    profile.add_argument('--migrate-legacy',action='store_true',
                         help='clear all legacy MCP grants when entering profile mode')
    revoke=sub.add_parser('profile-revoke',help='revoke one named local profile')
    revoke.add_argument('profile')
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
        r=change_settings(db,lambda cfg:change_legacy(cfg,a))
    elif a.cmd in ('profile-set','profile-revoke'):
        r=change_settings(db,lambda cfg:change_profile(cfg,a))
    elif a.cmd=='profile-list':
        cfg=db.permissions()
        if 'mcp_profiles' in cfg:
            r={'mode':'profiles','profiles':cfg['mcp_profiles']}
        else:
            r={'mode':'legacy','mcp_allowed_projects':cfg.get('mcp_allowed_projects',[]),
               'mcp_archive_projects':cfg.get('mcp_archive_projects',[])}
    else:
        r=db.status(a.project)
    print(json.dumps(r,ensure_ascii=False,indent=2))
if __name__=='__main__':
    main()
