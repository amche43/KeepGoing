"""Build an unsigned per-user x64 MSI using 64-bit Windows Python 3.12."""
import hashlib
import json
import msilib as m
from msilib import schema, sequence
from pathlib import Path
import tempfile
import uuid
from package_portable import ROOT, APP, EXT

NAMESPACE = uuid.UUID('54bbd838-594e-4d7e-9415-090aaf9bc45c')


def guid(name):
    return '{' + str(uuid.uuid5(NAMESPACE, name)).upper() + '}'


def build(target, version, *, probe=None):
    # Test products never share identifiers, user registry keys or paths with real builds.
    name = 'KeepGoing'
    if probe is not None:
        name = 'KGTest' + uuid.UUID(probe).hex
    def code(label):
        return guid(label if probe is None else name + label)

    db = m.init_database(str(target),schema,name,code('product'+version),version,'KeepGoing')
    def add(table, *rows):
        m.add_data(db, table, list(rows))
    for table in sequence.tables:
        # Discover related products before checking downgrade conditions.
        # Remove old files inside the transaction, before installing unversioned files.
        order = {'FindRelatedProducts': 50, 'RemoveExistingProducts': 1520}
        add(table, *((action, condition, order.get(action, position))
                     for action, condition, position in getattr(sequence,table) if position > 0))
    add('Property', ('UpgradeCode',code('upgrade')), ('ARPNOMODIFY','1'),
        ('ARPURLINFOABOUT','https://github.com/amche43/KeepGoing'),
        ('SecureCustomProperties','KGOLDER;KGNEWER'))
    add('Upgrade', (code('upgrade'),None,version,None,0,None,'KGOLDER'),
        (code('upgrade'),version,None,None,2,None,'KGNEWER'))
    add('LaunchCondition',('Installed OR NOT KGNEWER','A newer KeepGoing version is already installed.'))
    add('Directory',('TARGETDIR',None,'SourceDir'),('LocalAppDataFolder','TARGETDIR','.'),
        ('ProgramMenuFolder','TARGETDIR','.'),('Programs','LocalAppDataFolder','Programs'),
        ('APPDIR','Programs','KGAPP|'+name),('Extension','APPDIR','KGEXT|KeepGoing'),
        ('Locales','Extension','_locales'),('English','Locales','en'),('Chinese','Locales','zh_CN'))
    feature=m.Feature(db,'Desktop','KeepGoing','KeepGoing desktop and browser extension',1)
    cab=m.CAB('payload.cab')
    dirs={'.':'APPDIR','KeepGoing':'Extension','KeepGoing/_locales/en':'English','KeepGoing/_locales/zh_CN':'Chinese'}
    for folder in dirs.values():
        add('Component',(folder,code(folder),folder,260,None,'Key'+folder))
        add('FeatureComponents',(feature.id,folder))
        add('Registry',('Key'+folder,1,'Software\\'+name+'\\Installer',folder,version,folder))
        add('RemoveFile',('Cleanup'+folder,folder,None,folder,2))
    add('RemoveFile',('CleanupLocales','Extension',None,'Locales',2))
    files=[APP,'en.json','run.cjs','Start.cmd','Start-EN.cmd','Start-ZH.cmd']
    files += ['KeepGoing/'+s for s in EXT if s.endswith(('.js','.json','.html','.png','.ico'))]
    for i,relative in enumerate(files):
        path=ROOT/relative
        folder=dirs[Path(relative).parent.as_posix()]
        number,key=cab.append(str(path),f'Payload{i}',None)
        add('File',(key,folder,f'KG{i}|{path.name}',path.stat().st_size,None,None,512,number))
    add('Shortcut',('MainLink','ProgramMenuFolder','KGAPP|'+name,'APPDIR',
                    '[APPDIR]KeepGoingDesktop.exe',None,'KeepGoing',None,None,None,1,'APPDIR'))
    cab.commit(db)
    db.Commit()
    return files


if __name__=='__main__':
    if not m.AMD64:
        raise RuntimeError('Use x64 Python 3.12')
    manifest=json.loads((ROOT/'KeepGoing/manifest.json').read_text('utf-8-sig'))
    out=ROOT.parent/('KeepGoing-'+manifest['version_name']+'-x64.msi')
    with tempfile.TemporaryDirectory(dir=ROOT.parent) as tmp:
        path=Path(tmp)/out.name
        files=build(path,manifest['version'])
        path.replace(out)
    digest=hashlib.sha256(out.read_bytes()).hexdigest()
    out.with_suffix('.msi.sha256').write_text(digest+'  '+out.name+'\n','ascii')
    print(out,len(files),digest)


