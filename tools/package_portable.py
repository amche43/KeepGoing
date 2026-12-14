"""Build a portable Windows archive from the current packaged EXE."""
import hashlib
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
from zipfile import ZipFile, ZIP_DEFLATED

ROOT = Path(__file__).resolve().parents[1]
APP = 'KeepGoingDesktop.exe'
FILES = [APP, 'en.json', 'run.cjs', 'Start.cmd', 'Start-EN.cmd', 'Start-ZH.cmd',
         'docs/快速开始.txt', 'docs/QUICKSTART.en.md', 'examples/示例模板.json', 'examples/example.en.json',
         'README.md', 'README.en.md', 'docs/RC-CHECKS.md', 'docs/RC-CHECKS.en.md']
FILES += ['docs/使用说明.txt','docs/USAGE.en.md','docs/BUILD.md','docs/BUILD.en.md']
EXT = ['manifest.json', 'KeepGoing.ico',
       'pair.html', 'pair.js', 'adapters.js', 'locale.js', 'panel.js',
       'policy.js', 'worker.js', 'workflows.js', 'workflows-en.js',
       '_locales/en/messages.json', '_locales/zh_CN/messages.json']
EXT += [f'icon{s}.png' for s in ('',16,32,48,64,128)]
FILES += ['KeepGoing/' + s for s in EXT]
FILES += [f'docs/screens/{view}{lang}.png' for view in ('full','mini','float') for lang in ('','-en')]


def build():
    subprocess.run([sys.executable, '-B', str(ROOT/'tests/test_instance.py'), '--exe'],check=True)
    subprocess.run(['powershell.exe','-NoProfile','-File',str(ROOT/'tests/test_launchers.ps1')],check=True)
    version = json.loads((ROOT/'KeepGoing/manifest.json').read_text('utf-8-sig'))['version_name']
    target = ROOT.parent / f'KeepGoing-{version}-portable.zip'
    with tempfile.TemporaryDirectory(dir=ROOT.parent, prefix='KeepGoing 验收 ') as tmp:
        path = Path(tmp)
        archive = path / target.name
        with ZipFile(archive, 'w', ZIP_DEFLATED) as z:
            for name in FILES:
                source = ROOT / name
                if source.resolve() != source or not source.stat().st_size:
                    raise ValueError(name)
                if name.endswith('.json'):
                    json.loads(source.read_text('utf-8-sig'))
                z.write(source, name)
        with ZipFile(archive) as z:
            z.extractall(path)
            for name in FILES:
                if (path/name).read_bytes() != (ROOT/name).read_bytes():
                    raise ValueError(name)
        for lang in ('--zh','--en'):
            subprocess.run([str(path/APP),'--selftest',lang],cwd=path,timeout=60,check=True,
                           env=dict(os.environ,LOCALAPPDATA=str(path/'profile')))
            print('PASS',lang)
        digest = hashlib.sha256(archive.read_bytes()).hexdigest()
        archive.replace(target)
        target.with_suffix('.zip.sha256').write_text(digest+'  '+target.name+'\n','ascii')
        print(target, len(FILES), digest)


if __name__ == '__main__':
    build()
