"""Windows x64 Python 3.12. Registers temporary, separately named per-user MSI products."""
import sys
from pathlib import Path
_REPO = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(_REPO))
sys.path.insert(0, str(_REPO / 'tools'))
import os
import subprocess
import tempfile
import uuid
import winreg
import ctypes
import package_msi as pkg


def check(ok, message):
    if not ok:
        raise RuntimeError(message)


def main():
    token = uuid.uuid4().hex
    name = 'KGTest' + token
    root = Path(os.environ['LOCALAPPDATA']) / 'Programs' / name
    menu = ctypes.create_unicode_buffer(32768)
    check(ctypes.windll.shell32.SHGetFolderPathW(None, 2, None, 0, menu) == 0, 'Start menu')
    link = Path(menu.value) / (name + '.lnk')
    check(not root.exists() and not link.exists(), 'Unexpected existing test path')
    old, new = '1.99.1', '1.99.2'
    ids = {v:pkg.guid(name+'product'+v) for v in (old,new)}
    def installed(v):
        return ctypes.windll.msi.MsiQueryProductStateW(ids[v]) == 5
    def verify(v):
        check(installed(v) and link.is_file(), 'Missing product or shortcut')
        with winreg.OpenKey(winreg.HKEY_CURRENT_USER, 'Software\\'+name+'\\Installer') as key:
            check(winreg.QueryValueEx(key,'APPDIR')[0] == v, 'Wrong version')
        check((root/'Start.cmd').read_bytes().endswith(v.encode()), 'Stale script')
        for p in (pkg.ROOT / pkg.APP, pkg.ROOT/'KeepGoing/manifest.json'):
            check((root/p.relative_to(pkg.ROOT)).read_bytes()==p.read_bytes(), 'File mismatch')
    with tempfile.TemporaryDirectory(prefix='kg-msi-') as folder:
        tmp = Path(folder)
        def run(action, arg, label):
            log = tmp / (label+'.log')
            rc = subprocess.run(['msiexec.exe',action,str(arg),'/qn','/norestart','/L*v',str(log)]).returncode
            if rc and label != 'downgrade':
                lines=log.read_bytes().replace(bytes(1),b'').decode('utf8','replace').splitlines()
                for i,line in enumerate(lines):
                    if 'Return value 3' in line:
                        print('\n'.join(lines[max(0,i-8):i+1]))
                        break
            if label == 'downgrade':
                data = log.read_bytes().replace(bytes(1), b'')
                check(rc == 1603 and b'A newer KeepGoing version is already installed.' in data,
                      f'Unexpected downgrade result {rc}')
            else:
                check(rc == 0, f'{label} returned {rc}')
            print('PASS', label, flush=True)
        for v in ids:
            subprocess.run([sys.executable,'-B',__file__,token,v,str(tmp)],check=True)
        try:
            run('/i',tmp/(old+'.msi'),'install')
            verify(old)
            marker = root / 'unmanaged-test.txt'
            marker.write_text(token, encoding='ascii')
            run('/i',tmp/(new+'.msi'),'upgrade')
            verify(new)
            check(not installed(old),'Old product remains')
            run('/i',tmp/(old+'.msi'),'downgrade')
            verify(new)
            run('/x',ids[new],'uninstall')
            check(not installed(new) and not link.exists(),'Incomplete removal')
            check(list(root.iterdir()) == [marker] and marker.read_text('ascii') == token,
                  'Unexpected leftover or lost user file')
            marker.unlink()
            root.rmdir()
            print('PASS unmanaged file preserved')
            print('PASS cleanup')
        finally:
            for v in ids:
                if installed(v):
                    run('/x',ids[v],'cleanup'+v)


if __name__=='__main__':
    if len(sys.argv)==4:
        token, version, tmp = sys.argv[1:]
        uuid.UUID(token)
        check(version in ('1.99.1','1.99.2'), 'Invalid version')
        import shutil
        dest = Path(tmp)/version
        dest.mkdir()
        for file in [pkg.APP,'en.json','run.cjs','Start.cmd','Start-EN.cmd','Start-ZH.cmd']:
            shutil.copyfile(pkg.ROOT/file,dest/file)
        shutil.copytree(pkg.ROOT/'KeepGoing',dest/'KeepGoing')
        with (dest/'Start.cmd').open('ab') as f:
            f.write(b'\r\nrem '+version.encode())
        pkg.ROOT=dest
        pkg.build(Path(tmp)/(version+'.msi'),version,probe=token)
    elif sys.argv[1:]==['--run']:
        main()
    else:
        raise SystemExit('Use --run for a temporary Windows install/upgrade/downgrade/uninstall test.')
