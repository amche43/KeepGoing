"""Windows integration tests using a temporary profile and no model calls."""
import sys
from pathlib import Path
_REPO = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(_REPO))
import os
import subprocess
import tempfile
from kg_instance import DesktopLease

base = _REPO
if '--child' in sys.argv:
    lock = DesktopLease(sys.argv[-1])
    print(int(lock.primary), flush=True)
    if lock.primary:
        sys.stdin.readline()
    sys.exit()

with tempfile.TemporaryDirectory(prefix='KeepGoing 并发 ') as tmp:
    folder = Path(tmp) / 'KeepGoing'
    args = [sys.executable, '-B', __file__, '--child', str(folder)]
    children = []
    try:
        for _ in range(8):
            children.append(subprocess.Popen(args, stdin=subprocess.PIPE, stdout=subprocess.PIPE))
        winners = [p for p in children if p.stdout.readline().strip() == b'1']
        assert len(winners) == 1
        for p in children:
            if p not in winners:
                assert p.wait(timeout=10) == 0
        winners[0].kill()
        winners[0].wait(timeout=10)
    finally:
        for p in children:
            if p.poll() is None:
                p.kill()
            p.wait()
    owner = DesktopLease(folder)
    assert owner.primary
    owner.requested()
    other = DesktopLease(Path(tmp) / 'other')
    assert other.primary
    other.close()
    settings = folder / 'settings.json'
    settings.write_bytes(b'{}')
    commands = [[sys.executable,'-B',str(base / 'desktop.py')]]
    if '--exe' in sys.argv:
        commands.append([str(base / 'KeepGoingDesktop.exe')])
    for cmd in commands:
        for language in ('--zh', '--en'):
            subprocess.run(cmd+[language], env=dict(os.environ,LOCALAPPDATA=tmp),timeout=20,check=True)
            assert owner.requested() and not owner.requested()
            assert settings.read_bytes() == b'{}'
            print('PASS',cmd[0],language)
    owner.close()
    print('PASS one of eight, crash recovery, independent profiles, restore requests')
